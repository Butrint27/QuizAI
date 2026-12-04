from app.main import app


def test_academic_management_operations_registered_once_under_api_v1():
    paths = app.openapi()["paths"]
    assert "get" in paths["/api/v1/academics/management"]
    for resource in ("years", "semesters", "classes", "subjects", "assignments"):
        assert "post" in paths[f"/api/v1/academics/{resource}"]
        assert "put" in paths[f"/api/v1/academics/{resource}/{{resource_id}}"]
    assert not any("/api/v1/api/v1" in path for path in paths)
