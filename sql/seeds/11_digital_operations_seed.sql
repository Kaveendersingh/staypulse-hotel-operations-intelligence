-- StayPulse synthetic digital operations MVP; no real credentials or messages.
BEGIN;
SET LOCAL TIME ZONE 'UTC';
INSERT INTO staypulse.smart_locks
(physical_property_id,lock_code,room_number,manufacturer,model_name,serial_number,bridge_code,installation_date,configuration_date,mapping_date,go_live_date,battery_level,bridge_status,operational_status,last_telemetry_at)
SELECT p.physical_property_id,'SP-L-'||p.physical_property_id||'-'||r,r::text,'Synthetic Vendor','SP Demo','SP-SN-'||p.physical_property_id||'-'||r,'SP-B-'||p.physical_property_id||'-'||((r-1)/8+1),DATE '2025-11-20',DATE '2025-11-22',DATE '2025-11-24',DATE '2025-12-01',CASE WHEN r%19=0 THEN 8 WHEN r%11=0 THEN 18 ELSE 45+r%55 END,CASE WHEN ((r-1)/8+1)%13=0 THEN 'Offline' ELSE 'Online' END,'Live',TIMESTAMPTZ '2026-11-30 18:00+00'
FROM staypulse.physical_properties p CROSS JOIN LATERAL generate_series(1,p.contracted_rooms) r
WHERE p.smart_lock_enabled AND p.is_active
ON CONFLICT (lock_code) DO NOTHING;
CREATE TEMP TABLE digital_plan ON COMMIT DROP AS
WITH base AS (
 SELECT b.*, p.physical_property_id, pp.smart_lock_enabled, s.source_code,
 (b.checkin_date+pp.standard_checkin_time) AT TIME ZONE c.timezone AS scheduled,
 (b.checkout_date+pp.standard_checkout_time) AT TIME ZONE c.timezone AS expiry,
 CASE WHEN NOT pp.smart_lock_enabled THEN 'Property not enabled' WHEN s.source_code='OBA' THEN 'OBA' WHEN b.checkout_date-b.checkin_date>=15 AND s.source_code IN ('WEBSITE','APP','CALL','WALKIN','TA','PROMOTER') THEN 'Long stay' END AS excluded,
 (SELECT MIN(transaction_at) FROM staypulse.payments x WHERE x.booking_id=b.booking_id AND x.transaction_type='Payment' AND x.transaction_status='Successful' AND x.amount>=b.total_booking_value) AS paid_at
 FROM staypulse.bookings b JOIN staypulse.properties p USING(property_id)
 JOIN staypulse.physical_properties pp USING(physical_property_id) JOIN staypulse.cities c USING(city_id)
 JOIN staypulse.booking_sources s USING(booking_source_id) JOIN staypulse.booking_statuses st USING(booking_status_id)
 WHERE st.status_code IN ('CHECKED_IN','CHECKED_OUT') AND b.actual_checkin_at IS NOT NULL
), timing AS (
 SELECT *, greatest(booking_created_at,scheduled-interval '48 hours') AS link_at FROM base
), stages AS (
 SELECT *, greatest(link_at+interval '20 minutes',paid_at) AS completed_at FROM timing
)
SELECT *, (excluded IS NULL AND paid_at IS NOT NULL AND completed_at<=actual_checkin_at AND booking_id%10<>0) AS complete FROM stages;
INSERT INTO staypulse.checkin_events
(booking_id,event_sequence,event_type,scheduled_checkin_at,is_eligible,exclusion_reason,link_sent_at,form_started_at,guest_details_completed_at,identity_verified_at,payment_verified_at,terms_accepted_at,precheckin_completed_at,access_code_generated_at,access_code_shared_at,access_valid_from,access_valid_until,actual_checkin_at,checkin_method,failure_reason)
SELECT booking_id,1,'Initial',scheduled,excluded IS NULL,excluded,
 CASE WHEN excluded IS NULL AND link_at<=actual_checkin_at THEN link_at END,
 CASE WHEN complete THEN link_at+interval '2 minutes' END,
 CASE WHEN complete THEN link_at+interval '5 minutes' END,
 CASE WHEN complete THEN link_at+interval '10 minutes' END,
 CASE WHEN complete THEN greatest(paid_at,link_at) END,
 CASE WHEN complete THEN link_at+interval '15 minutes' END,
 CASE WHEN complete THEN completed_at END,
 CASE WHEN complete THEN completed_at END,
 CASE WHEN complete THEN least(actual_checkin_at,greatest(completed_at,scheduled-interval '2 hours')) END,
 CASE WHEN complete THEN least(scheduled,actual_checkin_at) END,
 CASE WHEN complete THEN greatest(expiry,actual_checkin_at+interval '1 minute') END,
 actual_checkin_at,CASE WHEN complete AND booking_id%37=0 THEN 'Alternative Access' WHEN complete THEN 'Digital' ELSE 'Reception' END,
 CASE WHEN excluded IS NULL AND NOT complete THEN CASE WHEN paid_at IS NULL OR paid_at>actual_checkin_at THEN 'Payment not verified before arrival' ELSE 'Incomplete pre-check-in' END WHEN complete AND booking_id%37=0 THEN 'Synthetic lock access failure' END
FROM digital_plan ON CONFLICT (booking_id,event_sequence) DO NOTHING;
-- Asset snapshot telemetry, not historical uptime or room allocation.
INSERT INTO staypulse.smart_lock_events(lock_id,event_type,event_status,event_at,battery_level,event_description)
SELECT l.lock_id,'Battery Reading',CASE WHEN l.battery_level<=20 THEN 'Warning' ELSE 'Informational' END,l.last_telemetry_at,l.battery_level,'SP-MVP battery snapshot'
FROM staypulse.smart_locks l WHERE l.lock_code LIKE 'SP-L-%' AND NOT EXISTS (SELECT 1 FROM staypulse.smart_lock_events e WHERE e.lock_id=l.lock_id AND e.event_description='SP-MVP battery snapshot');
INSERT INTO staypulse.smart_lock_maintenance(lock_id,maintenance_type,maintenance_category,priority,reported_at,sla_minutes,responsible_department,maintenance_status,battery_before,currency_code,resolution_notes)
SELECT l.lock_id,'Battery Replacement','Preventive',CASE WHEN l.battery_level<=10 THEN 'Critical' ELSE 'High' END,l.last_telemetry_at,CASE WHEN l.battery_level<=10 THEN 60 ELSE 240 END,'Housekeeping','Open',l.battery_level,co.currency_code,'SP-MVP battery task'
FROM staypulse.smart_locks l JOIN staypulse.physical_properties p USING(physical_property_id) JOIN staypulse.cities c USING(city_id) JOIN staypulse.countries co USING(country_id)
WHERE l.lock_code LIKE 'SP-L-%' AND l.battery_level<=20 AND NOT EXISTS (SELECT 1 FROM staypulse.smart_lock_maintenance m WHERE m.lock_id=l.lock_id AND m.resolution_notes='SP-MVP battery task');
-- Synthetic delivery logs only; no messages sent externally.
INSERT INTO staypulse.guest_communications(booking_id,checkin_event_id,channel_id,message_reference,idempotency_key,communication_direction,sender_type,message_content,scheduled_at,sent_at,delivered_at,delivery_status)
SELECT e.booking_id,e.checkin_event_id,c.channel_id,'SP-MVP-LINK-'||e.checkin_event_id||'-'||c.channel_id,'SP-MVP-LINK-'||e.checkin_event_id||'-'||c.channel_id,'Outbound','System','Synthetic pre-check-in invitation',e.link_sent_at,e.link_sent_at,CASE WHEN (e.booking_id+c.channel_id)%20<>0 THEN e.link_sent_at+interval '1 minute' END,CASE WHEN (e.booking_id+c.channel_id)%20=0 THEN 'Failed' ELSE 'Delivered' END
FROM staypulse.checkin_events e CROSS JOIN staypulse.communication_channels c
WHERE e.link_sent_at IS NOT NULL AND c.is_active AND upper(c.channel_code) IN ('WHATSAPP','SMS','EMAIL')
ON CONFLICT (idempotency_key) DO NOTHING;
COMMIT;
