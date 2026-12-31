"""Server-side round projection. Caller supplies the agreed population basis."""
from dataclasses import dataclass
import json
from pathlib import Path

IDENTITIES = json.loads(Path(__file__).with_name('identities.json').read_text())


def portrait(identity):
    name, bio = IDENTITIES[identity]
    return dict(identity=identity, name=name, bio=bio, sprite=f'/mdh/{identity}.svg')


@dataclass(frozen=True)
class Round:
    players: int
    start_ms: int
    custom: bool = False
    humans: int | None = None
    items: int | None = None
    lot_ms: int = 10000

    def __post_init__(self):
        if type(self.players) is not int or not 2 <= self.players <= 5:
            raise ValueError('players')
        if type(self.custom) is not bool or type(self.start_ms) is not int:
            raise ValueError('configuration')
        if not self.custom and (self.humans is not None or self.items is not None or self.lot_ms != 10000):
            raise ValueError('locked defaults')
        for n in (self.humans, self.items, self.lot_ms):
            if n is not None and (type(n) is not int or n <= 0):
                raise ValueError('positive integer required')
        if self.lot_ms is None:
            raise ValueError('missing duration')

    def state(self, now_ms):
        elapsed = now_ms - self.start_ms
        h = self.humans or 2*self.players+3
        i = self.items or 2*self.players+4
        index = None
        if elapsed < 0:
            phase, left = 'waiting', -elapsed
        elif elapsed < 60000:
            phase, left = 'human_preview', 60000-elapsed
        elif elapsed < 75000:
            phase, left = 'item_preview', 75000-elapsed
        elif elapsed < 75000+h*self.lot_ms:
            index, offset = divmod(elapsed-75000, self.lot_ms)
            phase, left = 'auction', self.lot_ms-offset
        else:
            phase, left = 'battle', 0
        return dict(phase=phase, remaining_ms=left, lot_index=index,
                    human_count=h, item_count=i, auction_duration_ms=h*self.lot_ms,
                    shop_open=index is not None, speech_open=index is not None,
                    aura_probability=0.15)
