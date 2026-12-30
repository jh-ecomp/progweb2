def test_smoke_healthcheck(client):
    resp = client.get("/health/")
    assert resp.status_code == 200
    assert resp.content == b"ok"


def test_django_admin_disponivel(client):
    resp = client.get("/admin/login/")
    assert resp.status_code == 200
    css_resp = client.get("/static/admin/css/base.css")
    assert css_resp.status_code == 200
    app_css_resp = client.get("/static/css/app.css")
    assert app_css_resp.status_code == 200
