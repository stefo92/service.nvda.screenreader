"""Reads the window XML of the current skin and evaluates what is on screen.

The structure (includes, parameters, defaults) is parsed once and cached; visibility and labels are evaluated by Kodi
at every call. Semantics follow Kodi's GUIIncludes, GUIControlFactory and GUIInfoLabel. `<constant>` needs no work here:
Kodi replaces constants only in positions, sizes and times, which are never spoken."""
import functools
import os
import re
import time
import xml.etree.ElementTree as ET

import xbmcaddon
import xbmcvfs

from .kodi import cond, info, ktr, log_exception
from .textutil import clean, unique

TEXT_TYPES = ('label', 'fadelabel', 'textbox')
# Types whose Control.GetLabel() is their own label, not the value or the focused item.
LABELLED_TYPES = TEXT_TYPES + ('button', 'togglebutton', 'radiobutton', 'colorbutton')
# The only tags that matter for speech; the rest is dropped while expanding.
KEPT_TAGS = frozenset((
    'controls', 'control', 'include', 'nested', 'visible', 'label', 'label2', 'altlabel', 'usealttexture', 'hinttext', 'info',
    'number', 'type', 'font', 'textcolor', 'focusedlayout'))
FALLBACK_FOLDERS = ('xml', '1080i', '16x9', '720p')
MAX_DEPTH = 40          # nesting of includes and variables: stops recursive definitions
MAX_VARIANTS = 8        # versions of a window kept for different results of its conditional includes
MAX_TEMPLATES = 4000
CHECK_FILES_EVERY = 5.0  # seconds

_PARAM = re.compile(r'\$PARAM\[([^\]]*)\]')
_EXPRESSION = re.compile(r'\$EXP\[([^\]]*)\]')
_TOKEN = re.compile(r'\$(INFO|ESCINFO|VAR|ESCVAR|LOCALIZE|NUMBER|ADDON|FEATURE)\[')
_LIST_ITEM = re.compile(r'(?<![\w.])(?=ListItem(?:NoWrap|Position|Absolute)?[.(])', re.I)
_NUMERIC = re.compile(r'[0-9]+\Z')
_RADIO_STATE = re.compile(r'\s*\([ *]\)\Z')
_BLANKS = re.compile(r'[ \t\r\n]+')
_TRANSPARENT = re.compile(r'00[0-9a-f]{6}\Z', re.I)
_COMMENT = re.compile(r'<!--.*?-->', re.S)
_DECLARATION = re.compile(r'\A\s*<\?xml.*?\?>', re.S)
_BARE_AMPERSAND = re.compile(r'&(?!(?:[a-zA-Z]+|#[0-9]+|#x[0-9a-fA-F]+);)')

_skin = None


def get_window(xmlfile):
    """The SkinWindow of `Window.Property(xmlfile)`, or None. Call it when a window opens, or at every poll."""
    global _skin
    try:
        if not xmlfile:
            return None
        root = xbmcvfs.translatePath('special://skin/')
        if _skin is None or _skin.root != root or _skin.is_stale():
            _skin = None
            _skin = _Skin(root)
        return _skin.window(xmlfile)
    except Exception:
        log_exception('skinxml: cannot read {}'.format(xmlfile))
        return None


def _never_raise(default):
    def decorate(method):
        @functools.wraps(method)
        def wrapper(self, *args, **kwargs):
            try:
                return method(self, *args, **kwargs)
            except Exception:
                log_exception('skinxml: {} failed in {}'.format(method.__name__, self.name))
                return default()
        return wrapper
    return decorate


class SkinWindow:
    """One window of the skin. Texts and visibility refer to the window Kodi is showing now."""

    def __init__(self, name, skin, controls):
        self.name, self._skin, self._controls = name, skin, controls
        self._by_id = {}
        for control in _walk(controls):
            if control.id:
                self._by_id.setdefault(control.id, []).append(control)

    @_never_raise(list)
    def texts(self, exclude_ids=()):
        result = []
        self._collect(self._controls, _Evaluation(self._skin), frozenset(exclude_ids), result)
        return [text for text in unique(result) if _is_speakable(text)]

    @_never_raise(lambda: None)
    def control_type(self, control_id):
        control = self._find(control_id)
        return control.type if control else None

    @_never_raise(str)
    def control_label(self, control_id):
        evaluation = _Evaluation(self._skin)
        control = self._find(control_id, evaluation)
        return ' '.join(evaluation.control_texts(control)) if control else ''

    @_never_raise(str)
    def control_value(self, control_id):
        """Second label of a button, where skins put the current choice, or ''."""
        evaluation = _Evaluation(self._skin)
        control = self._find(control_id, evaluation)
        return evaluation.control_value(control) if control else ''

    @_never_raise(list)
    def item_texts(self, container_id):
        evaluation = _Evaluation(self._skin)
        container = self._find(container_id, evaluation)
        if not container or not container.layouts:
            return []
        layout = next((l for l in container.layouts if evaluation.all_hold(l.conditions)), container.layouts[0])
        result = []
        self._collect(layout.children, evaluation, (), result)
        result = unique(result)
        # Symbols alone are decoration, unless the item has nothing else, such as '..' for the parent folder.
        return [text for text in result if _is_speakable(text)] or result

    @_never_raise(str)
    def resolve(self, text, container_id=None):
        return clean(_Evaluation(self._skin).text(text, container_id))

    def _find(self, control_id, evaluation=None):
        """The control with that id; when the skin reuses the id, the visible one."""
        found = self._by_id.get(control_id)
        if not found:
            return None
        if len(found) == 1:
            return found[0]
        evaluation = evaluation or _Evaluation(self._skin)
        return next((c for c in found if evaluation.on_screen(c)), found[0])

    def _collect(self, controls, evaluation, exclude_ids, result):
        for control in controls:
            if not control.has_text or (control.id and control.id in exclude_ids) or not evaluation.visible(control):
                continue
            if control.type in TEXT_TYPES:
                result.extend(evaluation.control_texts(control))
            else:
                self._collect(control.children, evaluation, exclude_ids, result)


class _Control:
    """What speech needs of a control. `container` is the id of the list whose layout holds it."""
    __slots__ = ('type', 'id', 'conditions', 'labels', 'labels2', 'alt_labels', 'use_alt', 'children', 'layouts', 'parent',
                 'container', 'has_text')


class _Layout:
    __slots__ = ('conditions', 'children')


def _walk(controls):
    for control in controls:
        yield control
        for child in _walk(control.children):
            yield child


class _Evaluation:
    """Asks Kodi, never twice for the same thing. Lives as long as one call."""

    def __init__(self, skin):
        self._skin = skin
        self._conditions, self._infos = {}, {}

    def holds(self, condition):
        value = self._conditions.get(condition)
        if value is None:
            word = condition.strip().lower()
            value = word in ('', 'true', 'yes') or word not in ('false', 'no') and cond(condition)
            self._conditions[condition] = value
        return value

    def all_hold(self, conditions):
        return all(self.holds(condition) for condition in conditions)

    def visible(self, control):
        """Visibility of the control itself, not of its ancestors."""
        if not self.all_hold(control.conditions):
            return False
        # Kodi's code and add-ons also hide controls, regardless of the skin's conditions.
        return not control.id or control.container is not None or not self.holds(
            '!Control.IsVisible({})'.format(control.id))

    def on_screen(self, control):
        while control:
            if not self.visible(control):
                return False
            control = control.parent
        return True

    def control_texts(self, control):
        """Texts of a control: the one set by code, otherwise those of the skin."""
        labels = control.labels
        if control.alt_labels and self.all_hold(control.use_alt):
            labels = control.alt_labels
        texts = [self._label(label, control.container) for label in labels]
        texts = [text for text in texts if text]
        if control.type != 'fadelabel':
            del texts[1:]
        if control.id and control.container is None and control.type in LABELLED_TYPES:
            current = self.info('Control.GetLabel({})'.format(control.id))
            if control.type == 'radiobutton':  # Kodi appends the state: 'Shuffle (*)' or 'Shuffle ( )'
                current = _RADIO_STATE.sub('', current)
            current = clean(current)
            # A fadelabel only reports the label it is showing now, so keep all of the skin's.
            if current and current not in texts:
                return [current]
        return texts

    def control_value(self, control):
        return next(filter(None, (self._label(label, control.container) for label in control.labels2)), '')

    def _label(self, label, container):
        text, fallback = label
        return clean(self.text(text, container)) or clean(self.text(fallback, container))

    def info(self, name):
        value = self._infos.get(name)
        if value is None:
            value = self._infos[name] = info(name)
        return value

    def text(self, text, container=None, depth=0):
        return self._render(self._skin.template(text, container), container, depth) if text else ''

    def _render(self, parts, container, depth):
        return ''.join(part if isinstance(part, str) else self._part(part, container, depth) for part in parts)

    def _part(self, part, container, depth):
        kind, name, prefix, suffix = part
        if kind == 'LOCALIZE':
            return ktr(name)
        if kind == 'ADDON':
            return _addon_string(name)
        value = self.info(name) if kind == 'INFO' else self._variable(name, container, depth)
        if not value:
            return ''
        return self._render(prefix, container, depth) + value + self._render(suffix, container, depth)

    def _variable(self, name, container, depth):
        if depth < MAX_DEPTH:
            for condition, text in self._skin.variable(name, container):
                if self.holds(condition):
                    return self.text(text, container, depth + 1)
        return ''


def _is_speakable(text):
    """False for bullets and separators."""
    return any(c.isalnum() for c in text)


def _scoped(text, container):
    """Inside a list, ListItem means the item of that list and not of the focused one."""
    return _LIST_ITEM.sub('Container({}).'.format(container), text) if container else text


def _addon_string(reference):
    addon_id, _, string_id = reference.strip().partition(' ')
    try:
        return xbmcaddon.Addon(addon_id).getLocalizedString(int(string_id))
    except (RuntimeError, ValueError):  # add-on not installed, or not a number
        return ''


def _parse_template(text, container):
    """Split a label into plain strings and (kind, name, prefix parts, suffix parts)."""
    parts, position = [], 0
    while True:
        match = _TOKEN.search(text, position)
        end = _closing_bracket(text, match.end()) if match else -1
        if end < 0:
            parts.append(_unescape(text[position:]))
            return [part for part in parts if part != '']
        parts.append(_unescape(text[position:match.start()]))
        parts.append(_parse_token(match.group(1), text[match.end():end], container))
        position = end + 1


def _parse_token(kind, body, container):
    if kind == 'NUMBER':
        return body
    if kind == 'FEATURE':  # name of a game controller button: Kodi has no infolabel for it
        return body.split(',')[0]
    if kind == 'LOCALIZE':
        return (kind, int(body), (), ()) if _NUMERIC.match(body.strip()) else ''
    if kind == 'ADDON':
        return kind, body, (), ()
    name, prefix, suffix = (_split_arguments(body) + ['', ''])[:3]
    kind = kind.replace('ESC', '')
    name = _scoped(name.strip(), container) if kind == 'INFO' else name.strip()
    return kind, name, _parse_template(prefix, container), _parse_template(suffix, container)


def _split_arguments(body):
    """Split at commas, except those inside a nested $INFO[...] or a tag."""
    arguments, depth, start = [], 0, 0
    for position, char in enumerate(body):
        if char == '[':
            depth += 1
        elif char == ']':
            depth -= 1
        elif char == ',' and depth <= 0:
            arguments.append(body[start:position])
            start = position + 1
    return arguments + [body[start:]]


def _closing_bracket(text, position):
    depth = 1
    for index in range(position, len(text)):
        if text[index] == '[':
            depth += 1
        elif text[index] == ']':
            depth -= 1
            if not depth:
                return index
    return -1


def _unescape(text):
    if '$' not in text:
        return text
    return text.replace('$COMMA', ',').replace('$LBRACKET', '[').replace('$RBRACKET', ']')


class _Skin:
    """Shared definitions of a skin (Includes.xml and the files it includes) and the windows parsed so far."""

    def __init__(self, root):
        self.root = root
        self.includes, self.defaults, self.variables, self.expressions = {}, {}, {}, {}
        self._files = {}        # path: modification time, None when missing
        self._windows = {}      # path: [(results of the conditional includes, SkinWindow or None)]
        self._templates, self._variables = {}, {}
        self._checked = time.time()
        self._folders = self._resolution_folders()
        self.load_includes('Includes.xml')

    def is_stale(self):
        """True when a file changed: skin updated, or includes rewritten by a helper such as Skin Shortcuts."""
        now = time.time()
        if 0 <= now - self._checked < CHECK_FILES_EVERY:
            return False
        self._checked = now
        current = _modification_times({os.path.dirname(path) for path in self._files})
        return any(current.get(os.path.normcase(path)) != stamp for path, stamp in self._files.items())

    def window(self, xmlfile):
        path = self._window_path(xmlfile)
        variants = self._windows.setdefault(path, [])
        evaluation = _Evaluation(self)
        for conditions, window in variants:
            if all(evaluation.holds(condition) == value for condition, value in conditions.items()):
                return window
        builder = _Builder(self, evaluation)
        window = None
        try:
            root = self._parse(path)
            if root is not None:
                window = SkinWindow(os.path.basename(path), self, builder.controls(root))
        except Exception:
            log_exception('skinxml: cannot parse {}'.format(path))
        # A failure is remembered too, or it would be logged at every poll.
        variants.insert(0, (builder.conditions, window))
        del variants[MAX_VARIANTS:]
        return window

    def template(self, text, container):
        key = (text, container)
        parts = self._templates.get(key)
        if parts is None:
            if len(self._templates) >= MAX_TEMPLATES:
                self._templates.clear()
            if _NUMERIC.match(text.strip()):
                parts = [('LOCALIZE', int(text), (), ())]
            else:
                parts = _parse_template(self.expand_expressions(text), container)
            self._templates[key] = parts
        return parts

    def variable(self, name, container):
        """The (condition, text) pairs of a variable, as seen from inside that list."""
        key = (name, container)
        if key not in self._variables:
            self._variables[key] = [(_scoped(self.expand_expressions(condition), container), text)
                                    for condition, text in self.variables.get(name, ())]
        return self._variables[key]

    def expand_expressions(self, text, depth=0):
        if '$EXP[' not in text or depth > MAX_DEPTH:
            return text
        return self.expand_expressions(
            _EXPRESSION.sub(lambda match: '[' + self.expressions.get(match.group(1), 'false') + ']', text), depth + 1)

    def load_includes(self, name):
        """Read the definitions of a file. As in Kodi, the first definition of a name wins."""
        path = self._skin_file(name)
        if path in self._files:
            return
        root = self._parse(path)
        if root is None:
            return
        for node in root:
            key = node.get('name')
            if node.tag == 'default':
                self.defaults.setdefault(node.get('type'), node)
            elif node.tag == 'expression' and key:
                self.expressions.setdefault(key, _text(node) or 'false')
            elif node.tag == 'variable' and key and key not in self.variables:
                self.variables[key] = [(value.get('condition', ''), _text(value)) for value in node.iter('value')]
        for node in root.findall('include'):
            if node.get('file'):
                if _Evaluation(self).holds(self.expand_expressions(node.get('condition', ''))):
                    self.load_includes(node.get('file'))
            elif node.get('name') and node.get('name') not in self.includes:
                self.includes[node.get('name')] = _definition(node)

    def _parse(self, path):
        """Root element, or None when the file is missing or hopeless."""
        self._files[path] = _modified(path)
        if self._files[path] is None:
            return None
        with open(path, 'rb') as stream:
            data = stream.read()
        try:
            return ET.fromstring(data)
        except ET.ParseError:
            pass
        # Kodi's parser forgives a few common mistakes, Python's does not.
        text = _COMMENT.sub('', _DECLARATION.sub('', data.decode('utf-8-sig', 'replace')))
        try:
            return ET.fromstring(_BARE_AMPERSAND.sub('&amp;', text).strip())
        except ET.ParseError:
            log_exception('skinxml: invalid XML in {}'.format(path))
            return None

    def _resolution_folders(self):
        root = self._parse(os.path.join(self.root, 'addon.xml'))
        entries = list(root.iter('res')) if root is not None else []
        entries.sort(key=lambda entry: entry.get('default', '').lower() != 'true')
        folders = [entry.get('folder') for entry in entries if entry.get('folder')]
        return list(dict.fromkeys(folders)) or list(FALLBACK_FOLDERS)

    def _skin_file(self, name):
        paths = [os.path.normpath(os.path.join(self.root, folder, name)) for folder in self._folders]
        return next((path for path in paths if os.path.isfile(path)), paths[0])

    def _window_path(self, xmlfile):
        if '://' in xmlfile:
            xmlfile = xbmcvfs.translatePath(xmlfile)
        return os.path.normpath(xmlfile) if os.path.isabs(xmlfile) else self._skin_file(xmlfile)


def _modified(path):
    try:
        return os.stat(path).st_mtime
    except OSError:
        return None


def _modification_times(folders):
    """{path: time} of every file in the folders. On Windows much faster than one stat() per file."""
    result = {}
    for folder in folders:
        try:
            with os.scandir(folder) as entries:
                result.update((os.path.normcase(entry.path), entry.stat().st_mtime) for entry in entries)
        except OSError:
            pass
    return result


def _text(node):
    """Text of an element, with line breaks of the source collapsed like Kodi's parser does."""
    return _BLANKS.sub(' ', node.text).strip() if node.text else ''


def _definition(node):
    """(element holding the content, default parameters) of an <include name="...">."""
    defaults = {}
    for param in node.findall('param'):
        value = param.get('default', param.get('value'))
        defaults[param.get('name')] = _text(param) if value is None else value
    body = node.find('definition')
    return (node if body is None else body), defaults


class _Scope:
    """What $PARAM and <nested/> stand for while an include is being expanded."""
    __slots__ = ('params', 'nested', 'nested_scope', 'depth')

    def __init__(self, params, nested=None, nested_scope=None, depth=0):
        self.params, self.nested, self.nested_scope, self.depth = params, nested, nested_scope, depth

    def fill(self, text):
        if not text or '$PARAM[' not in text:
            return text or ''
        return _PARAM.sub(lambda match: self.params.get(match.group(1), ''), text)

    def is_undefined(self, text):
        match = _PARAM.match(text)
        return bool(match) and match.end() == len(text) and match.group(1) not in self.params


class _Builder:
    """Turns a window file into _Control objects, recording the conditions of the includes it met."""

    def __init__(self, skin, evaluation):
        self._skin, self._evaluation = skin, evaluation
        self.conditions = {}

    def controls(self, root):
        result = []
        for node in self._expand(root, _Scope({})):
            if node.tag == 'controls':
                result.extend(self._controls(node, None, None))
        return result

    def _expand(self, parent, scope):
        """Children of an element, with includes and parameters replaced."""
        result = []
        for node in parent:
            if node.tag not in KEPT_TAGS:
                continue
            if node.tag == 'include':
                result.extend(self._expand_include(node, scope))
            elif node.tag == 'nested':
                if scope.nested is not None:
                    result.extend(self._expand(scope.nested, scope.nested_scope))
            else:
                copy = ET.Element(node.tag, {key: scope.fill(value) for key, value in node.attrib.items()})
                copy.text = scope.fill(_text(node))
                copy.extend(self._expand(node, scope))
                if copy.tag == 'control':
                    self._add_defaults(copy)
                result.append(copy)
        return result

    def _expand_include(self, node, scope):
        if not self._include_applies(scope.fill(node.get('condition'))) or scope.depth > MAX_DEPTH:
            return []
        if node.get('file'):
            self._skin.load_includes(scope.fill(node.get('file')))
        definition = self._skin.includes.get(scope.fill(node.get('content') or _text(node)))
        if definition is None:
            return []
        body, defaults = definition
        params = dict(defaults)
        for param in node.findall('param'):
            value = param.get('value')
            value = _text(param) if value is None else value
            # Passing on a parameter that was never given leaves the default in place.
            if not scope.is_undefined(value):
                params[param.get('name')] = scope.fill(value)
        return self._expand(body, _Scope(params, node, scope, scope.depth + 1))

    def _include_applies(self, condition):
        if not condition:
            return True
        condition = self._skin.expand_expressions(condition)
        self.conditions[condition] = value = self._evaluation.holds(condition)
        return value

    def _add_defaults(self, node):
        defaults = self._skin.defaults.get(_control_type(node))
        if defaults is not None:
            node.extend(self._expand(defaults, _Scope({})))

    def _controls(self, parent, parent_control, container):
        return [self._control(node, parent_control, container) for node in parent if node.tag == 'control']

    def _control(self, node, parent, container):
        control = _Control()
        control.type = _control_type(node)
        control.id = _number(node.get('id'))
        control.parent, control.container = parent, container
        control.conditions = self._conditions(node.findall('visible'), container)
        control.labels = _labels(node, 'label')
        if not control.labels:
            control.labels = [('$NUMBER[%s]' % n.text, '') for n in node.findall('number') if n.text]
            control.labels += [('$INFO[%s]' % n.text, '') for n in node.findall('info') if n.text]
        if not control.labels and control.type == 'edit':
            control.labels = _labels(node, 'hinttext')
        control.labels2 = _labels(node, 'label2')
        control.alt_labels = _labels(node, 'altlabel')
        control.use_alt = self._conditions(node.findall('usealttexture'), container) or ('false',)
        control.children = self._controls(node, control, container)
        control.layouts = self._layouts(node, control.id)
        if control.type in TEXT_TYPES:
            control.has_text = bool(control.labels or control.id) and not _is_invisible(node)
        else:
            control.has_text = any(child.has_text for child in control.children)
        return control

    def _layouts(self, node, container):
        result = []
        for child in node.findall('focusedlayout'):
            layout = _Layout()
            condition = child.get('condition')
            layout.conditions = (self._condition(condition, container),) if condition else ()
            layout.children = self._controls(child, None, container)
            result.append(layout)
        return result

    def _conditions(self, nodes, container):
        return tuple(self._condition(node.text, container) for node in nodes if node.text)

    def _condition(self, text, container):
        return _scoped(self._skin.expand_expressions(text), container)


def _labels(node, tag):
    return [(child.text or '', child.get('fallback', '')) for child in node.findall(tag)
            if child.text or child.get('fallback')]


def _control_type(node):
    return (node.get('type') or node.findtext('type') or '').strip().lower()


def _number(text):
    text = (text or '').strip()
    return int(text) if _NUMERIC.match(text) else 0


def _is_invisible(node):
    """Texts drawn without a font or in a fully transparent colour: tricks used for measuring and spacing."""
    font, colour = node.find('font'), node.find('textcolor')
    return (font is not None and font.text in (None, '', '-')) or (
        colour is not None and bool(_TRANSPARENT.match(colour.text or '')))
