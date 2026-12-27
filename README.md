# Zippto Night Owl
Dashboard: `streamlit run app.py`. Report: report.pdf (`python report.py <data folder>`). SQL: analyze.py and answers.csv.

Run: `pip install pandas` then `python analyze.py <folder with the dataset files>`.

## Verdict
Nights lose Rs 21.52 per order after store cost (day: +97.17). Each night order earns Rs 48.71 before the store cost.
Free delivery raised night orders per user 14.85%, but night margin per user (before store cost) fell from 40.30 to 27.82.

## Walkthrough notes
- UTC fix: legacy_pos rows end in Z, so add 5:30, otherwise night orders are misclassified.
- Duplicates: the same order_id appears from both app and legacy_pos; keep one.
- Night = IST hour 0-3. Since launch = from 2026-09-28.
- Margin = 22% of (GMV - discount) + delivery fee - rider - Rs 7 packaging - Rs 2300 per night store per night.
- Store cost counts all 16 night stores on all nights, including nights with no orders.
- On-time = delivered_minutes <= promised_minutes.
- Refunds are not deducted from margin (cost sheet formula); deducting them gives -34.44 per night order.
- Experiment lift = free per-user orders / control per-user orders - 1, over all assigned users.
