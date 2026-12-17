from types import SimpleNamespace

from vanadiel_nexus.core.set_manager import list_order


def _s(*keys):
    return SimpleNamespace(keys=list(keys), path='sets.' + '.'.join(keys))


def test_base_set_first_then_modes_in_rotation_order_then_names():
    """S40 P7: the order no longer depends on the order the reader hands sets over."""
    shuffled = [_s('engaged', 'Defensive'), _s('engaged', 'DW'), _s('engaged'), _s('engaged', 'Accuracy'),
                _s('idle', 'Recovery'), _s('idle'), _s('idle', 'Defensive')]
    paths = [s.path for s in sorted(shuffled, key=list_order)]
    assert paths == ['sets.engaged', 'sets.engaged.Accuracy', 'sets.engaged.Defensive', 'sets.engaged.DW',
                     'sets.idle', 'sets.idle.Defensive', 'sets.idle.Recovery']
    assert paths == [s.path for s in sorted(reversed(shuffled), key=list_order)]
