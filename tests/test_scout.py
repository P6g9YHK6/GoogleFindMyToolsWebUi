def test_scout_endpoint_is_a_placeholder(client):
    resp = client.post("/api/scout/sightings", json={"scout_id": "x", "sightings": []})
    assert resp.status_code == 501
