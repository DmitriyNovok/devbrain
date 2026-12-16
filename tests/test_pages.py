from fastapi.testclient import TestClient

from app.main import create_app


def test_index_page_is_served() -> None:
    client = TestClient(create_app())

    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")

    html = response.text
    assert '<html lang="ru">' in html
    assert "Поиск" in html
    assert 'id="question"' in html
    assert 'id="clear-button"' in html
    assert 'id="ask-button"' in html
    assert "Модель думает" in html
