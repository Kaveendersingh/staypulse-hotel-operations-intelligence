-- StayPulse: synthetic reviews and RCA MVP; synthetic database only.
BEGIN;
SET LOCAL TIME ZONE 'UTC';
CREATE TEMP TABLE sp_review_plan ON COMMIT DROP AS
WITH eligible AS (
 SELECT b.booking_id,b.actual_checkout_at,
 row_number() OVER (ORDER BY md5(b.booking_id::text || ':review42')) AS rn,
 count(*) OVER () AS total
 FROM staypulse.bookings b JOIN staypulse.booking_statuses s USING (booking_status_id)
 WHERE s.status_code='CHECKED_OUT' AND b.actual_checkout_at IS NOT NULL
 AND b.actual_checkout_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
), sources AS (
 SELECT *,row_number() OVER (ORDER BY review_source_id) AS rn,count(*) OVER () AS total
 FROM staypulse.review_sources WHERE is_active
)
SELECT e.booking_id,s.review_source_id,s.max_rating,
 CASE WHEN mod(e.rn,20)<13 THEN 8+mod(e.rn,3)
 WHEN mod(e.rn,20)<17 THEN 6+mod(e.rn,2) ELSE 2+mod(e.rn,3) END AS score,
 least(e.actual_checkout_at + (1+mod(e.rn,72))*interval '1 hour',TIMESTAMPTZ '2026-11-30 23:59:59+00') AS review_at
FROM eligible e JOIN sources s ON s.rn=1+mod(e.rn-1,s.total)
WHERE e.rn<=round(e.total*0.40);
-- Select one or two distinct issues for each unhappy review.
CREATE TEMP TABLE sp_issue_plan ON COMMIT DROP AS
SELECT p.booking_id,c.issue_category_id,c.l2_category,c.default_department
FROM sp_review_plan p CROSS JOIN LATERAL (
 SELECT i.* FROM staypulse.issue_categories i
 WHERE i.is_active AND i.l2_category IN ('Check-in Delay','Unresponsive Staff','Toiletries Missing','Towels Missing','Wi-Fi Unavailable','Delayed Housekeeping','Delayed Room Service','Room Cleanliness','Unpleasant Smell','Old Furniture','AC Not Working','Plumbing Issue','Breakfast Quality','Hot Water Unavailable','Rude Staff')
 ORDER BY md5(p.booking_id::text || ':' || i.issue_category_id::text)
 LIMIT (1+mod(p.booking_id,2))
) c WHERE p.score<5;
INSERT INTO staypulse.reviews (booking_id,review_source_id,external_review_reference,original_rating,rating_scale,review_at,review_headline,positive_feedback,negative_feedback,review_language)
SELECT p.booking_id,p.review_source_id,'SP-MVP-REV-'||p.booking_id,p.score*p.max_rating/10,p.max_rating,p.review_at,
 CASE WHEN p.score>=8 THEN 'Enjoyable stay' WHEN p.score>=5 THEN 'Average stay' ELSE 'Stay needs improvement' END,
 CASE WHEN p.score>=8 THEN 'Comfortable stay and helpful staff.' WHEN p.score>=5 THEN 'The location was convenient.' END,
 CASE WHEN p.score<5 THEN (SELECT string_agg(i.l2_category,'; ' ORDER BY i.issue_category_id) FROM sp_issue_plan i WHERE i.booking_id=p.booking_id) WHEN p.score<8 THEN 'Some aspects of the stay could improve.' END,'en'
FROM sp_review_plan p ON CONFLICT (review_source_id,external_review_reference) DO NOTHING;
INSERT INTO staypulse.review_issues (review_id,issue_category_id,issue_description,severity,controllability,responsible_department,extraction_method,created_at)
SELECT r.review_id,i.issue_category_id,'Synthetic guest complaint: '||i.l2_category,
 CASE WHEN i.l2_category IN ('AC Not Working','Hot Water Unavailable','Room Cleanliness','Rude Staff') THEN 'High' WHEN i.l2_category IN ('Towels Missing','Toiletries Missing') THEN 'Low' ELSE 'Medium' END,
 'Controllable',i.default_department,'Synthetic',r.review_at
FROM sp_issue_plan i JOIN staypulse.reviews r ON r.booking_id=i.booking_id AND r.external_review_reference='SP-MVP-REV-'||i.booking_id
WHERE r.rating_category='Unhappy' ON CONFLICT (review_id,issue_category_id) DO NOTHING;
INSERT INTO staypulse.review_rca (review_issue_id,internal_fact_check,root_cause,corrective_action,preventive_action,action_owner,target_date,rca_status,created_at,submitted_at,closed_at,updated_at)
SELECT i.review_issue_id,'Simulated fact check: '||c.l2_category,
 CASE WHEN i.responsible_department='Housekeeping' THEN 'Room readiness checklist not verified' WHEN i.responsible_department='Engineering' THEN 'Preventive maintenance check missed' ELSE 'Service quality check missed' END,
 'Inspect and address: '||c.l2_category,'Introduce supervisor verification and track repeat issues',i.responsible_department||' Lead', (r.review_at+interval '72 hours')::date,
 CASE WHEN r.review_at+interval '48 hours' < TIMESTAMPTZ '2026-12-01 00:00:00+00' AND mod(i.review_issue_id,5)<>0 THEN 'Closed' ELSE 'Pending' END,
 r.review_at,
 CASE WHEN r.review_at+interval '48 hours' < TIMESTAMPTZ '2026-12-01 00:00:00+00' AND mod(i.review_issue_id,5)<>0 THEN r.review_at+interval '24 hours' END,
 CASE WHEN r.review_at+interval '48 hours' < TIMESTAMPTZ '2026-12-01 00:00:00+00' AND mod(i.review_issue_id,5)<>0 THEN r.review_at+interval '48 hours' END,
 r.review_at
FROM staypulse.review_issues i JOIN staypulse.reviews r USING (review_id) JOIN staypulse.issue_categories c USING (issue_category_id)
WHERE r.external_review_reference='SP-MVP-REV-'||r.booking_id ON CONFLICT (review_issue_id) DO NOTHING;
COMMIT;
