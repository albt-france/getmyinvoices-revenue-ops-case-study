-- 10_portal_incident.sql : E7. (1) detection: weekly portal-connection tickets per portal vs the trailing
-- 8-week median (alert at >= 4x and >= 20 tickets); (2) impact: accounts exposed to the alerted portal vs not.
CREATE OR REPLACE TABLE out_portal_alerts AS
WITH w AS (
  SELECT date_trunc('week', ticket_date)::DATE AS week, portal_id, count(*) AS tickets
  FROM stg_tickets WHERE category = 'portal_connection' AND portal_id IS NOT NULL GROUP BY ALL),
g AS (
  SELECT wk.week, p.portal_id, coalesce(w.tickets, 0) AS tickets
  FROM (SELECT DISTINCT week FROM w) wk CROSS JOIN (SELECT DISTINCT portal_id FROM w) p
  LEFT JOIN w USING (week, portal_id)),
x AS (
  SELECT *, median(tickets) OVER (PARTITION BY portal_id ORDER BY week ROWS BETWEEN 8 PRECEDING AND 1 PRECEDING) AS base
  FROM g)
SELECT week, portal_id, tickets, round(base, 2) AS baseline, round(tickets / greatest(base, 2), 2) AS ratio
FROM x WHERE week >= DATE '2024-03-04' AND tickets >= 20 AND tickets >= 4 * greatest(base, 2)
ORDER BY week, portal_id;

CREATE OR REPLACE TABLE incident AS
SELECT portal_id, min(week) AS first_week, max(week) AS last_week FROM out_portal_alerts GROUP BY 1;

CREATE OR REPLACE TABLE incident_groups AS
WITH active AS (
  SELECT DISTINCT account_id FROM stg_subscriptions
  WHERE start_date <= DATE '2026-02-10' AND (end_date IS NULL OR end_date > DATE '2026-02-10')),
exp AS (
  SELECT DISTINCT c.account_id FROM stg_connections c JOIN incident i USING (portal_id)
  WHERE c.connected_on < i.first_week)
SELECT a.account_id, e.account_id IS NOT NULL AS exposed FROM active a LEFT JOIN exp e USING (account_id);

CREATE OR REPLACE TABLE out_incident_impact AS
WITH inv AS (
  SELECT g.exposed,
         avg(CASE WHEN p.week_start >= DATE '2026-01-06' AND p.week_start < DATE '2026-02-03' THEN p.invoices_retrieved END) AS inv_pre,
         avg(CASE WHEN p.week_start >= DATE '2026-02-10' AND p.week_start <= DATE '2026-02-27' THEN p.invoices_retrieved END) AS inv_during
  FROM incident_groups g JOIN stg_product p USING (account_id)
  WHERE p.week_start >= DATE '2026-01-06' AND p.week_start <= DATE '2026-02-27' GROUP BY 1),
tk AS (
  SELECT g.exposed,
         count(*) FILTER (WHERE t.ticket_date >= DATE '2026-01-06' AND t.ticket_date < DATE '2026-02-10') / 5.0 AS tk_pre_week,
         count(*) FILTER (WHERE t.ticket_date >= DATE '2026-02-10' AND t.ticket_date <= DATE '2026-03-05') / (24 / 7.0) AS tk_during_week
  FROM incident_groups g JOIN stg_tickets t USING (account_id) WHERE t.category <> 'cancellation' GROUP BY 1),
ch AS (
  SELECT g.exposed, count(*) AS accounts,
         avg(coalesce(c.churn_date > DATE '2026-02-10' AND c.churn_date <= DATE '2026-04-11', false)::INT) AS churn_60d
  FROM incident_groups g LEFT JOIN stg_churn c USING (account_id) GROUP BY 1)
SELECT ch.exposed, ch.accounts, round(inv.inv_pre, 2) AS inv_per_week_pre, round(inv.inv_during, 2) AS inv_per_week_during,
       round(inv.inv_during / inv.inv_pre - 1, 4) AS inv_change,
       round(tk.tk_pre_week / ch.accounts * 100, 3) AS tickets_per_100_accounts_week_pre,
       round(tk.tk_during_week / ch.accounts * 100, 3) AS tickets_per_100_accounts_week_during,
       round(tk.tk_during_week / tk.tk_pre_week, 2) AS ticket_ratio,
       round(ch.churn_60d, 4) AS churn_60d
FROM ch JOIN inv USING (exposed) JOIN tk USING (exposed) ORDER BY exposed DESC;

CREATE OR REPLACE TABLE out_incident_summary AS
WITH em AS (
  SELECT sum(a.mrr) AS exposed_mrr FROM incident_groups g JOIN acct_mrr a USING (account_id)
  WHERE g.exposed AND a.month = '2026-01')
SELECT (SELECT string_agg(DISTINCT portal_id, ',') FROM out_portal_alerts) AS alerted_portals,
       (SELECT min(week) FROM out_portal_alerts) AS first_alert_week,
       (SELECT max(week) FROM out_portal_alerts) AS last_alert_week,
       e.accounts AS exposed_accounts, e.inv_change AS exposed_inv_change, n.inv_change AS other_inv_change,
       round(e.ticket_ratio / n.ticket_ratio, 2) AS ticket_ratio_vs_others,
       e.churn_60d AS exposed_churn_60d, n.churn_60d AS other_churn_60d,
       round(e.churn_60d / n.churn_60d, 2) AS churn_ratio,
       round(em.exposed_mrr, 2) AS exposed_mrr_jan_2026,
       -- excess churn attributable to the outage: exposed MRR x (exposed - other 60-day churn rate)
       round(em.exposed_mrr * (e.churn_60d - n.churn_60d), 2) AS excess_churn_mrr
FROM out_incident_impact e, out_incident_impact n, em WHERE e.exposed AND NOT n.exposed;
