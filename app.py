import pandas as pd, streamlit as st
st.set_page_config(page_title="Zippto Night Owl", layout="wide")
NIGHTS, STORE_COST = 56, 2300

@st.cache_data
def load():
    d = pd.read_csv("orders_clean.csv.gz")
    d["ist"] = pd.to_datetime(d.ist)
    d = d[d.ist >= "2026-08-03"]
    since = d.ist >= "2026-09-28"
    d["week"] = (d.ist.dt.normalize() - pd.Timestamp("2026-08-03")).dt.days // 7 + 1
    d["band"] = pd.cut(d.hr, [-1,3,5,11,16,21,23], labels=["00-04","04-06","06-12","12-17","17-22","22-24"]).astype(str)
    d["margin"] = .22*(d.gmv-d.discount) + d.delivery_fee - d.rc - 7
    night = since & (d.hr < 4)
    stores = d[night].groupby("city").store_id.nunique()   # night-enabled stores
    share = stores*NIGHTS*STORE_COST / d[night].groupby("city").size()
    d.loc[night, "margin"] -= d[night].city.map(share)
    d["on_time"] = d.delivered_minutes <= d.promised_minutes
    return d

d = load()
st.title("Zippto Night Owl")
st.caption("Cleaned, delivered orders. Weeks 9 to 16 are after night launch. Night store cost is spread over night orders by city.")
for col, label in [("city","City"),("band","Hour band (IST)"),("week","Week"),("experiment_group","Experiment group")]:
    pick = st.sidebar.multiselect(label, sorted(d[col].unique()), placeholder="All")
    if pick: d = d[d[col].isin(pick)]
if d.empty: st.warning("No orders match these filters."); st.stop()

def summary(x):
    per_customer = x.groupby("customer_id").size()
    return {"Orders": len(x), "GMV (₹)": round(x.gmv.sum()), "AOV (₹)": round(x.gmv.mean(),2),
            "Margin/order (₹)": round(x.margin.mean(),2), "Repeat rate %": round(100*(per_customer>=2).mean(),2),
            "On-time %": round(100*x.on_time.mean(),2)}
for c,(k,v) in zip(st.columns(6), summary(d).items()): c.metric(k, f"{v:,}")

weekly = d.groupby("week").agg(orders=("gmv","size"), gmv=("gmv","sum"), aov=("gmv","mean"), margin_per_order=("margin","mean"), on_time=("on_time","mean"))
metric = st.selectbox("Weekly trend", weekly.columns)
st.line_chart(weekly[metric])

st.subheader("Drill-down")
order = ["city","store_id","band","week","experiment_group"]
by = st.selectbox("Break down by", order)
st.dataframe(pd.DataFrame({k: summary(x) for k,x in d.groupby(by)}).T, width="stretch")
key = st.selectbox(f"See orders for one {by}", sorted(d[by].unique()))
st.dataframe(d[d[by]==key].head(500), width="stretch", hide_index=True)
