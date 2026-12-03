-- StayPulse synthetic financial MVP. Run only against synthetic database.
BEGIN;
-- Deterministic payment plans; no real payment or credit authorization.
CREATE TEMP TABLE financial_plan ON COMMIT DROP AS
SELECT b.*, s.status_code, p.physical_property_id,
       CASE WHEN s.status_code = 'CANCELLED' THEN 0.5
            WHEN s.status_code = 'NO_SHOW' THEN 0.5
            WHEN s.status_code = 'CONFIRMED' THEN CASE WHEN mod(b.booking_id,3)=0 THEN 0 ELSE 0.5 END
            WHEN s.status_code = 'CHECKED_IN' THEN 0.5 ELSE 1 END AS fraction
FROM staypulse.bookings b
JOIN staypulse.booking_statuses s USING (booking_status_id)
JOIN staypulse.properties p USING (property_id);

INSERT INTO staypulse.payments
(booking_id,payment_type_id,transaction_reference,transaction_type,transaction_status,amount,currency_code,transaction_at,remarks)
SELECT b.booking_id,t.payment_type_id,'SP-MVP-P-'||b.booking_id,'Payment','Successful',round(b.total_booking_value*b.fraction,2),b.currency_code,
CASE WHEN b.status_code IN ('CHECKED_OUT','CHECKED_IN') AND mod(b.booking_id,2)=0 THEN coalesce(b.actual_checkin_at,b.booking_created_at) ELSE b.booking_created_at END,
'Synthetic MVP'
FROM financial_plan b
JOIN staypulse.payment_types t ON t.payment_code = CASE mod(b.booking_id,4) WHEN 0 THEN 'CASH' WHEN 1 THEN 'CREDIT_CARD' WHEN 2 THEN 'DEBIT_CARD' ELSE 'PAYMENT_LINK' END
WHERE round(b.total_booking_value*b.fraction,2)>0
ON CONFLICT (transaction_reference) DO NOTHING;

INSERT INTO staypulse.payments
(booking_id,payment_type_id,transaction_reference,transaction_type,transaction_status,parent_payment_id,amount,currency_code,transaction_at,remarks)
SELECT p.booking_id,p.payment_type_id,'SP-MVP-R-'||p.booking_id,'Refund','Successful',p.payment_id,
CASE WHEN mod(p.booking_id,2)=0 THEN p.amount ELSE round(p.amount*0.5,2) END,p.currency_code,greatest(b.cancelled_at,p.transaction_at),'Synthetic MVP cancellation refund'
FROM staypulse.payments p JOIN financial_plan b USING (booking_id)
WHERE p.transaction_reference='SP-MVP-P-'||p.booking_id AND b.status_code='CANCELLED'
AND round(p.amount*0.5,2)>0
ON CONFLICT (transaction_reference) DO NOTHING;

-- Ancillary table has no natural unique key. Replace only our tagged rows.
DELETE FROM staypulse.ancillary_revenue WHERE service_description LIKE 'SP-MVP:%';
INSERT INTO staypulse.ancillary_revenue
(physical_property_id,booking_id,revenue_category_id,service_date,service_description,quantity,unit_price,currency_code,revenue_status)
SELECT b.physical_property_id,b.booking_id,r.revenue_category_id,b.checkin_date,'SP-MVP: guest service',1,round(b.total_booking_value*0.05,2),b.currency_code,'Recognized'
FROM financial_plan b JOIN staypulse.revenue_categories r ON r.category_code=CASE mod(b.booking_id,3) WHEN 0 THEN 'BREAKFAST' WHEN 1 THEN 'LAUNDRY' ELSE 'ROOM_SERVICE' END
WHERE b.status_code='CHECKED_OUT' AND mod(b.booking_id,3)=0 AND b.checkin_date BETWEEN DATE '2025-12-01' AND DATE '2026-11-30';

-- Retained cancellation/no-show charges, not room revenue.
INSERT INTO staypulse.ancillary_revenue
(physical_property_id,booking_id,revenue_category_id,service_date,service_description,quantity,unit_price,currency_code,revenue_status)
SELECT b.physical_property_id,b.booking_id,r.revenue_category_id,CASE WHEN b.status_code='CANCELLED' THEN b.cancelled_at::date ELSE b.checkin_date END,'SP-MVP: retained booking charge',1,sum(CASE WHEN p.transaction_type='Payment' THEN p.amount ELSE -p.amount END),b.currency_code,'Recognized'
FROM financial_plan b JOIN staypulse.payments p USING (booking_id)
JOIN staypulse.revenue_categories r ON r.category_code=CASE WHEN b.status_code='CANCELLED' THEN 'CANCELLATION' ELSE 'NO_SHOW' END
WHERE b.status_code IN ('CANCELLED','NO_SHOW') AND p.transaction_status='Successful' AND p.transaction_reference IN ('SP-MVP-P-'||b.booking_id,'SP-MVP-R-'||b.booking_id)
GROUP BY b.physical_property_id,b.booking_id,r.revenue_category_id,b.status_code,b.cancelled_at,b.checkin_date,b.currency_code
HAVING sum(CASE WHEN p.transaction_type='Payment' THEN p.amount ELSE -p.amount END)>0;

-- Illustrative fixed FX assumptions: USD per unit of local currency, not historical market quotes.
INSERT INTO staypulse.exchange_rates(rate_date,currency_code,usd_conversion_rate,rate_source)
SELECT d::date,f.currency_code,f.rate,'Synthetic'
FROM generate_series(DATE '2025-12-01',DATE '2026-11-30',INTERVAL '1 day') d
CROSS JOIN (VALUES ('AED',0.272294),('SAR',0.266667),('BHD',2.659574),('MYR',0.23),('IDR',0.000062),('TRY',0.025)) f(currency_code,rate)
ON CONFLICT (rate_date,currency_code) DO NOTHING;
COMMIT;
