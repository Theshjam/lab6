import pytest

NOT_FOUND = {"detail": "Artwork not found"}
DUPLICATE = {"detail": "An artwork with that title and artist already exists"}


# ---------- GET (list and one) ----------


def test_list_artworks_empty(client):
    response = client.get("/artworks/")
    assert response.status_code == 200
    assert response.json() == []


def test_get_seeded_artwork(client, seeded_db):
    # Arrange: seeded_db has already loaded the 11 artworks (the Mona Lisa is first)
    expected = {"id": 1, **seeded_db[0]}

    # Act
    response = client.get("/artworks/1")

    # Assert
    assert response.status_code == 200
    assert response.json() == expected


@pytest.mark.parametrize(
    "method, use_body",
    [
        ("get", False),
        ("put", True),
        ("delete", False),
    ],
    ids=["get", "put", "delete"],
)
def test_artwork_not_found(client, sample_artwork, method, use_body):
    kwargs = {"json": sample_artwork} if use_body else {}
    response = client.request(method, "/artworks/9999", **kwargs)
    assert response.status_code == 404
    assert response.json() == NOT_FOUND


def test_non_integer_id(client):
    response = client.get("/artworks/mona-lisa")
    assert response.status_code == 422


# ---------- POST ----------


def test_create_artwork(client, sample_artwork):
    response = client.post("/artworks/", json=sample_artwork)
    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["id"], int)
    assert {k: v for k, v in body.items() if k != "id"} == sample_artwork


def test_create_artwork_is_saved(client, created_artwork):
    response = client.get(f"/artworks/{created_artwork['id']}")
    assert response.status_code == 200
    assert response.json() == created_artwork


def test_create_duplicate(client, created_artwork, sample_artwork):
    response = client.post("/artworks/", json=sample_artwork)
    assert response.status_code == 409
    assert response.json() == DUPLICATE


def test_create_duplicate_ignores_case(client, created_artwork, sample_artwork):
    shouty = {
        **sample_artwork,
        "title": sample_artwork["title"].upper(),
        "artist": sample_artwork["artist"].lower(),
    }
    response = client.post("/artworks/", json=shouty)
    assert response.status_code == 409
    assert response.json() == DUPLICATE


@pytest.mark.parametrize(
    "missing_field",
    ["title", "artist", "year", "medium", "museum", "image_url"],
)
def test_create_missing_field(client, sample_artwork, missing_field):
    body = {k: v for k, v in sample_artwork.items() if k != missing_field}
    response = client.post("/artworks/", json=body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", missing_field]


@pytest.mark.parametrize(
    "field, bad_value",
    [
        ("year", 3000),
        ("year", "nineteen-oh-seven"),
        ("title", ""),
        ("artist", ""),
    ],
    ids=["future-year", "year-not-int", "empty-title", "empty-artist"],
)
def test_create_invalid_value(client, sample_artwork, field, bad_value):
    response = client.post("/artworks/", json={**sample_artwork, field: bad_value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]


# ---------- PUT ----------


def test_update_artwork(client, created_artwork, updated_artwork):
    artwork_id = created_artwork["id"]
    expected = {"id": artwork_id, **updated_artwork}

    response = client.put(f"/artworks/{artwork_id}", json=updated_artwork)
    assert response.status_code == 200
    assert response.json() == expected

    # Make sure the change was saved, not just echoed back
    response = client.get(f"/artworks/{artwork_id}")
    assert response.status_code == 200
    assert response.json() == expected


def test_update_into_duplicate(client, seeded_db):
    mona_lisa = seeded_db[0]
    lady = seeded_db[1]
    body = {**lady, "title": mona_lisa["title"], "artist": mona_lisa["artist"]}

    response = client.put("/artworks/2", json=body)
    assert response.status_code == 409
    assert response.json() == DUPLICATE

    # Artwork 2 should be unchanged
    response = client.get("/artworks/2")
    assert response.status_code == 200
    assert response.json() == {"id": 2, **lady}


def test_update_same_title_and_artist_is_allowed(client, created_artwork):
    artwork_id = created_artwork["id"]
    body = {k: v for k, v in created_artwork.items() if k != "id"}
    body["museum"] = "Österreichische Galerie Belvedere"

    response = client.put(f"/artworks/{artwork_id}", json=body)
    assert response.status_code == 200
    assert response.json() == {"id": artwork_id, **body}


# ---------- DELETE ----------


def test_delete_artwork(client, created_artwork):
    artwork_id = created_artwork["id"]

    response = client.delete(f"/artworks/{artwork_id}")
    assert response.status_code == 204
    assert response.content == b""

    response = client.get(f"/artworks/{artwork_id}")
    assert response.status_code == 404
    assert response.json() == NOT_FOUND


# ---------- Pagination and filtering ----------


@pytest.mark.parametrize(
    "params, expected_count",
    [
        ({}, 10),
        ({"limit": 3}, 3),
        ({"limit": 0}, 0),
        ({"limit": 100}, 11),
        ({"skip": 8}, 3),
        ({"skip": 50}, 0),
    ],
    ids=["default-limit", "limit-3", "limit-0", "limit-100", "skip-8", "skip-past-end"],
)
def test_pagination_counts(client, seeded_db, params, expected_count):
    response = client.get("/artworks/", params=params)
    assert response.status_code == 200
    assert len(response.json()) == expected_count


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 101},
        {"limit": -1},
        {"skip": -1},
    ],
    ids=["limit-over-100", "negative-limit", "negative-skip"],
)
def test_pagination_invalid(client, params):
    response = client.get("/artworks/", params=params)
    assert response.status_code == 422


@pytest.mark.parametrize(
    "artist, expected_titles",
    [
        (
            "Claude Monet",
            ["Impression, Sunrise", "Woman with a Parasol – Madame Monet and Her Son"],
        ),
        ("da vinci", ["Mona Lisa", "Lady with an Ermine"]),
        ("monet", ["Impression, Sunrise", "Woman with a Parasol – Madame Monet and Her Son"]),
        ("Frida Kahlo", []),
    ],
    ids=["full-name", "partial-da-vinci", "partial-monet", "no-match"],
)
def test_filter_by_artist(client, seeded_db, artist, expected_titles):
    response = client.get("/artworks/", params={"artist": artist})
    assert response.status_code == 200
    assert [a["title"] for a in response.json()] == expected_titles
