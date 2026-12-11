"""
ToyyibPay integration — Malaysian payment gateway
Free setup, komisyen 1.1% + RM0.50 per transaksi
Docs: https://toyyibpay.com/apireference/
"""

import httpx
import logging
from datetime import datetime, timedelta
from config import (
    TOYYIBPAY_USER_SECRET_KEY,
    TOYYIBPAY_CATEGORY_CODE,
    WEBHOOK_URL,
    PLANS,
)
from database.db import create_payment, mark_payment_paid, upgrade_user

log = logging.getLogger("asistenai.payment")

BASE_URL = "https://toyyibpay.com/index.php/api"


# ── Create bill ───────────────────────────────────────────

async def create_bill(
    user_id: int,
    plan: str,
    amount: float,
    user_name: str,
    user_email: str = "",
    user_phone: str = "",
) -> str | None:
    """
    Cipta bil pembayaran di ToyyibPay.
    Returns bill_code (string) atau None kalau gagal.
    """
    ref_no = f"AI{user_id}{plan[:1].upper()}{int(datetime.now().timestamp())}"

    payload = {
        "userSecretKey":            TOYYIBPAY_USER_SECRET_KEY,
        "categoryCode":             TOYYIBPAY_CATEGORY_CODE,
        "billName":                 f"AsistenAI {plan.capitalize()} Plan",
        "billDescription":          f"Subscription {plan} 1 bulan · @AsistenAIBot",
        "billPriceSetting":         1,          # 1 = fixed price
        "billPayorInfo":            1,          # 1 = tanya info payer
        "billAmount":               int(amount * 100),  # dalam sen
        "billReturnUrl":            f"{WEBHOOK_URL}/payment/return",
        "billCallbackUrl":          f"{WEBHOOK_URL}/payment/callback",
        "billExternalReferenceNo":  ref_no,
        "billTo":                   user_name or "Pelanggan",
        "billEmail":                user_email,
        "billPhone":                user_phone,
        "billSplitPayment":         0,
        "billSplitPaymentArgs":     "",
        "billPaymentChannel":       0,          # 0 = semua channel (FPX, kad, e-wallet)
        "billContentEmail":         (
            f"Terima kasih kerana melanggan AsistenAI {plan.capitalize()}! "
            f"Subscription kau aktif untuk 30 hari. "
            f"Balik ke Telegram: https://t.me/AsistenAIBot"
        ),
        "billChargeToCustomer":     1,          # 1 = caj fee kepada customer
        "billExpiryDays":           1,          # bil expire selepas 1 hari
        "billExpiryDate":           "",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(f"{BASE_URL}/createBill", data=payload)
            resp.raise_for_status()
            data = resp.json()

        if data and isinstance(data, list) and data[0].get("BillCode"):
            bill_code = data[0]["BillCode"]
            await create_payment(user_id, bill_code, plan, amount)
            log.info(f"💳 Bill created: {bill_code} | user={user_id} plan={plan}")
            return bill_code
        else:
            log.error(f"ToyyibPay createBill error: {data}")
            return None

    except Exception as e:
        log.exception(f"ToyyibPay create_bill exception: {e}")
        return None


def get_payment_url(bill_code: str) -> str:
    """URL untuk hantar user pergi bayar."""
    return f"https://toyyibpay.com/{bill_code}"


# ── Handle callback ───────────────────────────────────────

async def handle_payment_callback(bill_code: str, status_id: str) -> int | None:
    """
    Dipanggil bila ToyyibPay POST ke /payment/callback.
    status_id: '1' = success, '2' = pending, '3' = fail

    Returns user_id kalau payment berjaya, None otherwise.
    """
    if status_id != "1":
        log.info(f"Payment not successful: bill={bill_code} status={status_id}")
        return None

    # Mark paid (idempotent — selamat kalau callback datang dua kali)
    payment = await mark_payment_paid(bill_code)
    if not payment:
        log.warning(f"Payment already processed or not found: {bill_code}")
        return None

    # Upgrade user
    user_id    = payment["user_id"]
    plan       = payment["plan"]
    expires_at = datetime.now() + timedelta(days=30)

    await upgrade_user(user_id, plan, expires_at)
    log.info(f"✅ User {user_id} upgraded to {plan} until {expires_at.date()}")

    return user_id


# ── Verify payment (manual check) ────────────────────────

async def verify_payment(bill_code: str) -> dict | None:
    """
    Semak status payment secara manual.
    Berguna kalau callback tak sampai.
    """
    payload = {
        "userSecretKey": TOYYIBPAY_USER_SECRET_KEY,
        "billCode":      bill_code,
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(f"{BASE_URL}/getBillTransactions", data=payload)
            resp.raise_for_status()
            data = resp.json()

        if data and isinstance(data, list) and len(data) > 0:
            txn = data[0]
            return {
                "bill_code":    bill_code,
                "status":       txn.get("billpaymentStatus"),
                "amount":       txn.get("billpaymentAmount"),
                "paid_at":      txn.get("billpaymentDate"),
                "ref":          txn.get("billExternalReferenceNo"),
            }
        return None

    except Exception as e:
        log.exception(f"verify_payment error: {e}")
        return None
