"""Everything worth knowing about an item, for the command that asks for it."""
from ..kodi import info, ktr
from ..textutil import clean, unique

# String of Kodi (None: no heading), infolabel of the item.
_FIELDS = (
    (None, 'Title'), (None, 'TVShowTitle'), (None, 'EpisodeName'), (557, 'Artist'), (558, 'Album'), (562, 'Year'),
    (180, 'Duration'), (515, 'Genre'), (563, 'RatingAndVotes'), (20339, 'Director'), (20417, 'Writer'),
    (572, 'Studio'), (20074, 'Mpaa'), (20457, 'Set'), (20416, 'Premiered'), (568, 'LastPlayed'), (19029, 'ChannelName'),
    (555, 'StartTime'), (24051, 'AddonVersion'), (21863, 'AddonCreator'), (None, 'AddonSummary'),
    (None, 'AddonDescription'), (None, 'Tagline'), (None, 'Plot'), (None, 'PlotOutline'),
    (None, 'Property(Artist_Description)'), (None, 'Property(Album_Description)'), (None, 'Comment'),
    (None, 'Property(Event.Description)'),
)
_TIME = 'StartTime'  # Kodi answers midnight for whatever is not a broadcast


def item_texts(prefix='ListItem.'):
    """prefix: 'ListItem.' or 'Container(50).ListItem.'"""
    texts = []
    on_air = info(prefix + 'ChannelName')
    for heading, name in _FIELDS:
        value = clean(info(prefix + name))
        if value and (name != _TIME or on_air):
            texts.append('{}: {}'.format(ktr(heading).rstrip(':'), value) if heading else value)
    return unique(texts)
