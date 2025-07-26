from fastapi.testclient import TestClient
from app.views import app

client = TestClient(app)

SAMPLE_TEXT = """
The quick brown fox jumps over the lazy dog. This is a test sentence for exercise generation.
Did you see the running cat? She sells sea shells on the sea shore. Learning is fun with examples.
"""

def test_generate_exercises():
    response = client.post("/generate_exercises/", files={"file": ("sample.txt", SAMPLE_TEXT)})
    assert response.status_code == 200
    data = response.json()
    assert "exercise_1" in data
    assert "exercise_2" in data
    assert "exercise_3" in data
    assert "exercise_4" in data

    for key in data:
        assert isinstance(data[key], dict)
        assert "answer" in data[key]