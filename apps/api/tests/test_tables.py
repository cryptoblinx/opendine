class TestTablesCrud:
    def test_owner_can_create_update_archive_and_restore_table(
        self, client, owner_headers, restaurant
    ):
        restaurant_id = restaurant["id"]

        create_res = client.post(
            f"/restaurants/{restaurant_id}/tables",
            json={
                "name": "Table Terrace 9",
                "min_capacity": 2,
                "max_capacity": 4,
                "zone": "terrace",
                "pos_x": 18.5,
                "pos_y": 24.0,
            },
            headers=owner_headers,
        )
        assert create_res.status_code == 201, create_res.text
        table_id = create_res.json()["id"]
        assert create_res.json()["pos_x"] == 18.5
        assert create_res.json()["pos_y"] == 24.0

        update_res = client.patch(
            f"/tables/{table_id}",
            json={
                "min_capacity": 3,
                "max_capacity": 6,
                "zone": "outdoor",
                "pos_x": 62.25,
                "pos_y": 41.75,
            },
            headers=owner_headers,
        )
        assert update_res.status_code == 200, update_res.text
        updated = update_res.json()
        assert updated["min_capacity"] == 3
        assert updated["max_capacity"] == 6
        assert updated["zone"] == "outdoor"
        assert updated["pos_x"] == 62.25
        assert updated["pos_y"] == 41.75

        delete_res = client.delete(f"/tables/{table_id}", headers=owner_headers)
        assert delete_res.status_code == 204, delete_res.text

        active_list = client.get(
            f"/restaurants/{restaurant_id}/tables", headers=owner_headers
        )
        assert active_list.status_code == 200, active_list.text
        assert all(t["id"] != table_id for t in active_list.json())

        all_list = client.get(
            f"/restaurants/{restaurant_id}/tables",
            params={"active_only": False},
            headers=owner_headers,
        )
        assert all_list.status_code == 200, all_list.text
        archived = [t for t in all_list.json() if t["id"] == table_id]
        assert len(archived) == 1
        assert archived[0]["is_active"] is False

        restore_res = client.post(f"/tables/{table_id}/restore", headers=owner_headers)
        assert restore_res.status_code == 200, restore_res.text
        assert restore_res.json()["is_active"] is True

    def test_diner_cannot_manage_tables(self, client, diner_headers, restaurant):
        restaurant_id = restaurant["id"]
        res = client.post(
            f"/restaurants/{restaurant_id}/tables",
            json={"name": "No Access", "min_capacity": 2, "max_capacity": 2},
            headers=diner_headers,
        )
        assert res.status_code == 403, res.text

    def test_min_capacity_cannot_exceed_max(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        res = client.post(
            f"/restaurants/{restaurant_id}/tables",
            json={"name": "Bad Table", "min_capacity": 6, "max_capacity": 4},
            headers=owner_headers,
        )
        assert res.status_code == 400, res.text
        assert "min_capacity cannot exceed max_capacity" in res.text

    def test_rejects_out_of_range_floor_coordinates(
        self, client, owner_headers, restaurant
    ):
        restaurant_id = restaurant["id"]
        create_res = client.post(
            f"/restaurants/{restaurant_id}/tables",
            json={
                "name": "Table Range",
                "min_capacity": 2,
                "max_capacity": 4,
            },
            headers=owner_headers,
        )
        assert create_res.status_code == 201, create_res.text
        table_id = create_res.json()["id"]

        bad_res = client.patch(
            f"/tables/{table_id}",
            json={"pos_x": 140, "pos_y": -10},
            headers=owner_headers,
        )
        assert bad_res.status_code == 422, bad_res.text
