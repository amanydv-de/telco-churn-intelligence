"""Churn risk scorer.  Run:  streamlit run app/app.py   (needs: pip install streamlit)"""
import streamlit as st
from scoring import score, ADDONS

st.set_page_config(page_title="Churn Risk Scorer", layout="centered")
st.title("Customer churn risk scorer")
st.caption("Enter a customer's details to get a churn probability and a suggested retention action.")

c1, c2 = st.columns(2)
with c1:
    contract = st.selectbox("Contract", ["Month-to-month", "One year", "Two year"])
    tenure = st.slider("Tenure (months)", 0, 72, 6)
    internet = st.selectbox("Internet service", ["Fiber optic", "DSL", "No"])
    payment = st.selectbox("Payment method", ["Electronic check", "Mailed check", "Bank transfer (automatic)", "Credit card (automatic)"])
    monthly = st.number_input("Monthly charges", 18.0, 120.0, 80.0)
with c2:
    no_net = internet == "No"
    addon_vals = {a: ("No internet service" if no_net else st.selectbox(a, ["No", "Yes"])) for a in ADDONS}
    senior = st.checkbox("Senior citizen"); partner = st.checkbox("Has partner"); dependents = st.checkbox("Has dependents")
    paperless = st.checkbox("Paperless billing", value=True)

cust = dict(gender="Male", SeniorCitizen=int(senior), Partner="Yes" if partner else "No", Dependents="Yes" if dependents else "No",
            tenure=tenure, PhoneService="Yes", MultipleLines="No", InternetService=internet, Contract=contract,
            PaperlessBilling="Yes" if paperless else "No", PaymentMethod=payment, MonthlyCharges=monthly, **addon_vals)
res = score(cust)
st.metric("Churn probability", f"{res['probability']*100:.0f}%", help=f"Contact cutoff from the cost analysis: {res['threshold']:.2f}")
st.subheader(f"Risk tier: {res['tier']}")
if res["tier"] == "High":
    st.error("Worth a retention offer. Typical levers: move to an annual contract, set up autopay, bundle tech support / online security.")
elif res["tier"] == "Medium":
    st.warning("Monitor. A light-touch nudge (autopay, add-on trial) may be enough.")
else:
    st.success("Low risk - no action needed.")
