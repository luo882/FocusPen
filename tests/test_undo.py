from focuspen.core.undo import UndoStack


def test_undo_redo():
    u = UndoStack()
    u.push("a", 1)
    u.push("ab", 2)
    assert u.can_undo and not u.can_redo
    assert u.undo("abc", 3) == ("ab", 2)
    assert u.undo("ab", 2) == ("a", 1)
    assert u.undo("a", 1) is None
    assert u.redo("a", 1) == ("ab", 2)
    assert u.can_redo


def test_limit():
    u = UndoStack(limit=3)
    for i in range(10):
        u.push(str(i), i)
    n = 0
    while u.undo("x", 0) is not None:
        n += 1
    assert n == 3
