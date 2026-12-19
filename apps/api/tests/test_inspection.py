from app.core.security import create_access_token


class TestInspectionEndpoint:
    def _setup_restaurant_with_shift(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        add = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "insp.worker@example.com",
                "full_name": "Insp Worker",
                "role": "staff",
            },
            headers=owner_headers,
        )
        token = create_access_token(add.json()["user_id"], token_version=0)
        staff_headers = {"Authorization": f"Bearer {token}"}
        staff_id = add.json()["id"]
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-in",
            json={},
            headers=staff_headers,
        )
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-out",
            json={},
            headers=staff_headers,
        )
        return restaurant_id

    def test_manager_creates_inspection_token(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        res = client.post(
            f"/restaurants/{restaurant_id}/inspection-tokens",
            json={"label": "ITSS Visita junio 2026"},
            headers=owner_headers,
        )
        assert res.status_code == 201, res.text
        data = res.json()
        assert "token" in data
        assert len(data["token"]) >= 32

    def test_inspector_can_fetch_labor_records_with_token(
        self, client, owner_headers, restaurant
    ):
        restaurant_id = self._setup_restaurant_with_shift(
            client, owner_headers, restaurant
        )
        token_res = client.post(
            f"/restaurants/{restaurant_id}/inspection-tokens",
            json={"label": "ITSS"},
            headers=owner_headers,
        )
        raw_token = token_res.json()["token"]

        records = client.get(
            f"/restaurants/{restaurant_id}/labor-records",
            headers={"Authorization": f"Bearer {raw_token}"},
        )
        assert records.status_code == 200, records.text
        data = records.json()
        assert "restaurant_id" in data
        assert "shifts" in data
        assert len(data["shifts"]) >= 1
        shift = data["shifts"][0]
        assert "clock_in" in shift
        assert "clock_out" in shift
        assert "break_minutes" in shift
        assert "worker_name" in shift

    def test_invalid_token_is_rejected(self, client, restaurant):
        restaurant_id = restaurant["id"]
        res = client.get(
            f"/restaurants/{restaurant_id}/labor-records",
            headers={"Authorization": "Bearer invalid-token-xyz"},
        )
        assert res.status_code == 401, res.text

    def test_no_token_is_rejected(self, client, restaurant):
        restaurant_id = restaurant["id"]
        res = client.get(f"/restaurants/{restaurant_id}/labor-records")
        assert res.status_code == 401, res.text
