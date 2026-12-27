"""Builds report.pdf. Run: python report.py <data_folder>"""
import runpy, pandas as pd
from reportlab.platypus import *
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
g = runpy.run_path("extra.py"); q = g["g"]["q"]; S = getSampleStyleSheet(); F = []
def H(t): F.append(Paragraph(t,S["Heading2"]))
def P(t): F.append(Paragraph(t,S["BodyText"]))
def T(df):
    t = Table([list(map(str,df.columns))]+df.astype(str).values.tolist(), repeatRows=1)
    t.setStyle([("FONTSIZE",(0,0),(-1,-1),7),("GRID",(0,0),(-1,-1),.3,colors.grey),("BACKGROUND",(0,0),(-1,0),colors.lightgrey)]); F.extend([t,Spacer(1,6)])
# break-even scenario: everyone behaves like control (fee charged)
c = q("""SELECT city, SUM(net_rev-var_cost) m, COUNT(*) n, COUNT(DISTINCT customer_id) u FROM s JOIN exp USING(customer_id)
 WHERE period='night' AND experiment_group='control' GROUP BY city""")
share = len(g["exp"])/(g["exp"].experiment_group=="control").sum()
fixed = c.city.map(g["fixed"])
sc = pd.DataFrame({"city":c.city,"night profit, 8 weeks, fee charged to all (Rs)":(c.m*share-fixed).round().astype(int),"per order (Rs)":((c.m*share-fixed)/(c.n*share)).round(2)})
print(sc.to_string(index=False))

H("CFO memo: night delivery")
P("<b>Decision:</b> Stop the night free-delivery waiver now. Do not expand nights. Keep Bengaluru open (profitable with the fee), keep Mumbai on a 4-week trial (near break-even), and close night delivery in Gurugram and Hyderabad.")
P("<b>Evidence 1.</b> Since launch a night order loses Rs 21.52, while a day order earns Rs 97.17. Before store cost a night order earns Rs 48.71; the store cost turns it negative. Hyderabad (-52.14) and Gurugram (-50.65) are worst.")
P("<b>Evidence 2.</b> Free delivery raised night orders per user by 14.9%, but cut night margin per user by Rs 12.48 (95% CI -14.16 to -10.80) and total margin per user by Rs 7.47 (p=0.02).")
P("<b>Evidence 3.</b> The habit does not last: weekly order lift fell from 36.6% in week 1 to 0% in week 8. It did not bring new night users (conversion +0.4 points, p=0.38).")
T(sc)
P("<b>Risks.</b> The scenario assumes all users behave like the control group and store costs stay fixed. Eight weeks is short. Closing nights may lose customers in ways this data cannot show. Refunds are not in the margin formula; including them worsens night margin to -34.44.")
F.append(PageBreak())
H("M1 Data quality"); T(g["M1"])
H("M2 Margin per order by hour band and city, since launch (Rs)"); T(g["M2"].reset_index())
P("Build-up: 22% of (GMV - discount) + delivery fee - rider cost for that hour - Rs 7 packaging; night orders also carry Rs 2300 per night-enabled store per night, including empty nights.")
H("M4 Experiment readout")
P(f"Randomisation: group sizes show no sample ratio mismatch (p={g['srm']:.2f}); city mix is balanced (p={g['city_p']:.2f}); pre-launch orders and GMV are balanced. Signup tenure differs by 3 days (p=0.009): statistically detectable but small. Intervals are normal approximation; tests are Welch, per assigned user.")
T(g["balance"]); T(g["effect"]); T(g["w"])
P("The falling weekly lift is consistent with a novelty effect. AOV compares only users who ordered at night, so it is descriptive.")
H("Bonus: do night users order more by day?"); T(g["habit"])
P("No visible change. This compares self-selected groups, so it is not causal.")
H("Bonus: 4-week night order forecast"); T(g["forecast"])
P(f"Linear trend plus day-of-week pattern on 56 days. Error on a 2-week holdout (trend only): {g['mape']:.1f}%. Treat as a rough guide.")
H("M7 AI judgment")
P("<b>Where AI helped:</b> an AI assistant (Claude) profiled the data and wrote the cleaning, SQL, statistics, dashboard and this report draft.")
P("<b>Checks made:</b> the same order in both source systems matched after the UTC to IST shift on inspected samples; row counts reconcile; hour-band margin for 00-04 equals the SQL night margin.")
P("<b>Where AI fell short:</b> its first version reported the free-delivery lift from a simple ratio, with no significance test or weekly check, so it missed that the lift fades to zero.")
H("M3 The 12 questions")
for r in pd.read_csv("answers.csv").itertuples():
    P(f"<b>Q{r.q}. {r.question}</b>"); P(str(r.answer).replace("<","&lt;")); F.append(Preformatted(r.query,S["Code"],maxLineLength=85,newLineChars=""))
SimpleDocTemplate("report.pdf",leftMargin=40,rightMargin=40,topMargin=36,bottomMargin=36).build(F)
