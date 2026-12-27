"""M1, M2, M4 and bonus. Run: python extra.py <data_folder>"""
import sys, runpy, numpy as np, pandas as pd
from scipy import stats
g = runpy.run_path("analyze.py"); q, raw, o = g["q"], g["raw"], g["o"]
D = sys.argv[1]
d = q("SELECT d.*, rider_cost_per_order rc FROM d JOIN rider ON rider.hour=d.hr")
d["cm"] = .22*(d.gmv-d.discount)+d.delivery_fee-d.rc-7
night = d.period.eq("night"); d.loc[night & d.since.eq(0), "period"] = "night"
# night store cost allocated evenly over night orders since launch, per city
stores = pd.read_csv(f"{D}/stores.csv"); nights = int(g["nights"])
fixed = stores[stores.night_enabled].groupby("city").size()*nights*2300
s = d[d.since==1].copy()
n = s[s.hr<4].groupby("city").size()
s.loc[s.hr<4,"cm"] -= s.city.map(fixed/n)
s["band"] = pd.cut(s.hr,[-1,3,5,11,16,21,23],labels=["00-04","04-06","06-12","12-17","17-22","22-24"])
M2 = s.pivot_table(index="band",columns="city",values="cm",observed=True).round(2)
M2["All"] = s.groupby("band",observed=True).cm.mean().round(2)

exp = pd.read_csv(f"{D}/experiment_assignment.csv")
cust = pd.read_csv(f"{D}/customers.csv")
u = exp.merge(cust,on="customer_id").set_index("customer_id")
def per(x, col="cm", how="size"):
    gb = x.groupby("customer_id"); r = gb.size() if how=="size" else gb[col].sum()
    return r.reindex(u.index).fillna(0)
sn = d[(d.since==1)&(d.hr<4)]; pre = d[d.since==0]; post = d[d.since==1]
u["pre_orders"]=per(pre); u["pre_gmv"]=per(pre,"gmv","sum"); u["tenure"]=(pd.Timestamp("2026-09-28")-pd.to_datetime(u.signup_date)).dt.days
u["converted"]=(per(sn)>0).astype(int); u["night_orders"]=per(sn); u["night_margin"]=per(sn,how="sum"); u["total_margin"]=per(post,how="sum"); u["day_orders"]=per(post[post.hr>=4])
T = u.experiment_group.eq("free_delivery")
def compare(col, x=u):
    a, b = x[x.experiment_group=="free_delivery"][col], x[x.experiment_group=="control"][col]
    diff = a.mean()-b.mean(); se = np.sqrt(a.var()/len(a)+b.var()/len(b))
    return [col, round(b.mean(),3), round(a.mean(),3), round(diff,3), f"{diff-1.96*se:.3f} to {diff+1.96*se:.3f}", f"{stats.ttest_ind(a,b,equal_var=False).pvalue:.2g}"]
H = ["metric","control","free","difference","95% CI","p-value"]
balance = pd.DataFrame([compare(c) for c in ["pre_orders","pre_gmv","tenure"]],columns=H)
srm = stats.chisquare([T.sum(),(~T).sum()]).pvalue
city_p = stats.chi2_contingency(pd.crosstab(u.city,u.experiment_group)).pvalue
aov = sn.groupby("customer_id").gmv.mean().to_frame("night_aov").join(u.experiment_group)
effect = pd.DataFrame([compare("converted"),compare("night_orders"),compare("night_aov",aov),compare("night_margin"),compare("total_margin"),compare("day_orders")],columns=H)
sn = sn.join(u.experiment_group,on="customer_id"); sn["week"]=(pd.to_datetime(sn.ist)-pd.Timestamp("2026-09-28")).dt.days//7+1
w = sn.groupby(["week","experiment_group"]).size().unstack()/u.experiment_group.value_counts()
w["lift_pct"]=(100*(w.free_delivery/w.control-1)).round(1); w = w.round(4).reset_index()

# M1
utc = raw.source_system.eq("legacy_pos")
rawhr = pd.to_datetime(raw.created_at.str.replace("T"," ").str.rstrip("Z")).dt.hour
isthr = (pd.to_datetime(raw.created_at.str.replace("T"," ").str.rstrip("Z"))+pd.to_timedelta(np.where(utc,330,0),unit="m")).dt.hour
M1 = pd.DataFrame([
 ["City spelling variants",int((~raw.city.isin(["Mumbai","Bengaluru","Gurugram","Hyderabad"])).sum()),"Mapped to 4 names"],
 ["UTC timestamps",int(utc.sum()),"+5:30 to IST"],
 ["...rows whose night/day flag changes",int(((rawhr<4)!=(isthr<4)).sum()),"Fixed by conversion"],
 ["Duplicate rows",int(g["n_dup"]),"One row per order_id"],
 ["Test orders (after de-duplication)",int(raw.drop_duplicates("order_id").is_test.sum()),"Removed"],
 ["Refund rows (after de-duplication)",int((o.status=="REFUNDED").sum()),"Netted against original order"],
 ["Cancelled orders",int((o.status=="CANCELLED").sum()),"Excluded"],
 ["Rows: raw",len(raw),""],["Rows: delivered after cleaning",len(d),""]],columns=["issue","rows","fix"])

# Bonus
day = post[post.hr>=4].groupby("customer_id").size().reindex(u.index).fillna(0)
prior = stats.ttest_ind(day[u.converted==1],day[u.converted==0],equal_var=False).pvalue
pre_day = u.pre_orders
habit = pd.DataFrame({"group":["night users","others"],"day orders before launch":[pre_day[u.converted==1].mean(),pre_day[u.converted==0].mean()],"day orders since launch":[day[u.converted==1].mean(),day[u.converted==0].mean()]}).round(3)
daily = sn.groupby(pd.to_datetime(sn.ist).dt.date).size()
daily = daily.iloc[:nights]
t = np.arange(len(daily)); slope, icpt = np.polyfit(t,daily.values,1)
dow = pd.Series(daily.values-(icpt+slope*t), index=pd.to_datetime(daily.index).dayofweek).groupby(level=0).mean()
dates = pd.date_range(daily.index[-1],periods=29)[1:]
fc = icpt+slope*np.arange(len(daily),len(daily)+28)+dow.reindex(dates.dayofweek).values
forecast = pd.DataFrame({"week":[1,2,3,4],"night_orders":fc.reshape(4,7).sum(1).round().astype(int)})
# holdout check: fit without last 2 weeks
h=14; sl,ic=np.polyfit(t[:-h],daily.values[:-h],1); mape=float(np.mean(np.abs(ic+sl*t[-h:]-daily.values[-h:])/daily.values[-h:])*100)
for k,v in dict(M1=M1,M2=M2,balance=balance,effect=effect,weekly=w,habit=habit,forecast=forecast,daily=daily.describe()).items(): print("\n##",k,"\n",v.to_string())
print("srm",srm,"city",city_p,"mape",mape)
# compact file for the dashboard
d.join(u.experiment_group,on="customer_id")[["customer_id","store_id","city","ist","hr","experiment_group","gmv","discount","delivery_fee","refund","promised_minutes","delivered_minutes","rc"]].to_csv("orders_clean.csv.gz",index=False)
