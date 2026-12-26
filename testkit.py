"""Помощник для проверок test_*.py: как ученик сдаёт домашнее задание."""


def save(client, hw_id, idx, answer, **extra):
    """Ответить на одно задание (без «Завершить»)."""
    return client.post("/api/homework/save", json={"hw_id": hw_id, "idx": idx, "answer": answer, **extra}).get_json()


def hand_in(client, hw_id, *answers):
    """Ответить на все задания по порядку и нажать «Завершить»."""
    for i, a in enumerate(answers):
        r = save(client, hw_id, i, a)
        assert r["ok"], r
    r = client.post("/api/homework/finish", json={"hw_id": hw_id}).get_json()
    assert r["ok"], r
    return r
