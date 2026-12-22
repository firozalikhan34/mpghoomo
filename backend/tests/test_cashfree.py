from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from backend import cashfree

def test_cashfree_requires_explicit_live_config(monkeypatch):
    monkeypatch.setenv("CASHFREE_ENABLED","1")
    monkeypatch.setenv("CASHFREE_APP_ID","test-client")
    monkeypatch.setenv("CASHFREE_SECRET_KEY","test-secret")
    monkeypatch.setenv("CASHFREE_MODE","sandbox")
    monkeypatch.setenv("APP_ENV","development")
    assert cashfree.credentials()
    assert cashfree.credentials("production") is None
    monkeypatch.setenv("APP_ENV","production")
    assert cashfree.credentials() is None
    monkeypatch.setenv("CASHFREE_MODE","production")
    monkeypatch.setenv("CASHFREE_LIVE_APPROVED","0")
    assert cashfree.credentials() is None
    monkeypatch.setenv("CASHFREE_LIVE_APPROVED","1")
    assert cashfree.credentials("production")
    assert cashfree.credentials("sandbox") is None

def test_cashfree_rejects_wrong_link_and_amount():
    row=SimpleNamespace(id="local123",offer_id="cashfree:sandbox",amount=17900,provider_id="")
    link={"link_id":"local123","cf_link_id":"12345","link_currency":"INR","link_amount":179,"link_url":"https://payments-test.cashfree.com/links/test","link_status":"ACTIVE","link_amount_paid":0}
    assert cashfree.check_link(row,link)==("cf_12345",link["link_url"])
    for changes in [{"link_id":"different"},{"link_currency":"USD"},{"link_amount":178.99},{"link_amount":179.001},{"link_url":"https://payments-test.cashfree.com.evil.example/links/test"},{"link_url":"https://payments.cashfree.com/links/test"},{"link_url":"http://payments-test.cashfree.com/links/test"},{"link_url":"https://payments-test.cashfree.com:444/links/test"}]:
        with pytest.raises(HTTPException) as exc:cashfree.check_link(row,{**link,**changes})
        assert exc.value.status_code==409
    for value in [None,True,"NaN","Infinity","1.001",-1]:
        with pytest.raises(HTTPException):cashfree.paise(value)
