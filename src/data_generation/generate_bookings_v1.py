"""Generate synthetic guest and booking CSVs from StayPulse master data."""
import os
import random
from datetime import timedelta, datetime, time
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo
import pandas as pd
from faker import Faker
from sqlalchemy import create_engine
from config import RANDOM_SEED, DATASET_CONFIG, START_DATE, END_DATE, RAW_DATA_DIR


def money(value):
    return Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def main():
    rng = random.Random(RANDOM_SEED)
    fake = Faker()
    fake.seed_instance(RANDOM_SEED)
    url = os.environ['DATABASE_URL'].replace('postgresql://', 'postgresql+psycopg://', 1)
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            listings = pd.read_sql('''SELECT p.property_id, p.physical_property_id,
                c.currency_code, ct.timezone
                FROM staypulse.properties p
                JOIN staypulse.physical_properties pp USING (physical_property_id)
                JOIN staypulse.cities ct USING (city_id)
                JOIN staypulse.countries c USING (country_id)
                WHERE p.is_active AND pp.is_active ORDER BY p.property_id''', conn).to_dict('records')
            rooms = pd.read_sql('''SELECT property_room_type_id, physical_property_id,
                base_nightly_rate, max_occupancy FROM staypulse.property_room_types
                WHERE is_active ORDER BY property_room_type_id''', conn, coerce_float=False).to_dict('records')
            sources = pd.read_sql('SELECT * FROM staypulse.booking_sources WHERE is_active', conn).set_index('source_code').to_dict('index')
            statuses = pd.read_sql('SELECT * FROM staypulse.booking_statuses', conn).set_index('status_code').to_dict('index')
    finally:
        engine.dispose()
    codes = ['BDC','AGODA','EXPEDIA','TRIP','WEBSITE','APP','CALL','WALKIN','OBA','TA','CORPORATE','PROMOTER']
    weights = [25,15,5,3,10,7,8,10,5,5,5,2]
    assert all(c in sources for c in codes)
    guests, bookings, items, nights = [], [], [], []
    for i in range(1, DATASET_CONFIG['guests'] + 1):
        guests.append(dict(guest_code=f'SPG{i:07d}', first_name=fake.first_name(), last_name=fake.last_name(), guest_segment=rng.choice(['Leisure','Business','Family','Corporate','Long Stay','Group'])))
    for i in range(1, DATASET_CONFIG['bookings'] + 1):
        p = rng.choice(listings)
        source = rng.choices(codes, weights)[0]
        s = sources[source]
        arrival = START_DATE + timedelta(days=rng.randrange((END_DATE-START_DATE).days+1))
        if rng.random() < .04:
            arrival = END_DATE + timedelta(days=rng.randint(1,14))
        duration = rng.choices([1,2,3,4,5,7,15,30],[15,25,25,12,10,8,4,1])[0]
        departure = arrival + timedelta(days=duration)
        tz = ZoneInfo(p['timezone'])
        cin = datetime.combine(arrival,time(14),tz)
        cout = datetime.combine(departure,time(12),tz)
        cutoff = datetime.combine(END_DATE,time(23,59,59),tz)
        created = cin - timedelta(days=0 if source=='WALKIN' else rng.randint(1,30),hours=1)
        created = min(created, cutoff)
        if source=='WALKIN' and arrival>END_DATE:
            source='CALL'; s=sources[source]
        draw = rng.random()
        status = ('CANCELLED' if draw<.10 else 'CONFIRMED' if arrival>END_DATE else 'NO_SHOW' if draw<.14 else 'CHECKED_OUT' if departure<=END_DATE else 'CHECKED_IN')
        invoice = f'SPB{i:09d}'
        total = Decimal('0'); adults_total=0; children_total=0
        eligible = [r for r in rooms if r['physical_property_id']==p['physical_property_id']]
        for seq in range(1,rng.choices([1,2,3],[82,15,3])[0]+1):
            r=rng.choice(eligible)
            adults=rng.randint(1,min(2,int(r['max_occupancy'])))
            children=rng.randint(0,min(2,int(r['max_occupancy'])-adults))
            adults_total+=adults; children_total+=children
            items.append(dict(invoice_number=invoice,room_sequence=seq,property_room_type_id=r['property_room_type_id'],adults=adults,children=children,item_status=statuses[status]['status_name']))
            for offset in range(duration):
                day=arrival+timedelta(days=offset)
                rate=money(Decimal(str(r['base_nightly_rate']))*Decimal(str(rng.choice([.9,1,1.1,1.2]))))
                discount=money(rate*Decimal(str(rng.choice([0,0,.05,.1]))))
                tax=money(0)
                total+=rate-discount+tax
                nights.append(dict(invoice_number=invoice,room_sequence=seq,stay_date=day,nightly_rate=rate,discount_amount=discount,tax_amount=tax,is_booked=status not in ['CANCELLED','NO_SHOW'],is_occupied=status in ['CHECKED_IN','CHECKED_OUT'] and day<=END_DATE))
        bookings.append(dict(invoice_number=invoice,property_id=p['property_id'],guest_code=rng.choice(guests)['guest_code'],booking_source_id=s['booking_source_id'],booking_status_id=statuses[status]['booking_status_id'],booking_created_at=created.isoformat(),checkin_date=arrival,checkout_date=departure,actual_checkin_at=cin.isoformat() if status in ['CHECKED_IN','CHECKED_OUT'] else None,actual_checkout_at=cout.isoformat() if status=='CHECKED_OUT' else None,adults=adults_total,children=children_total,currency_code=p['currency_code'],total_booking_value=total,commission_rate=rng.choice([5,10,15]) if s['is_commissionable'] else 0,cancellation_reason='Guest requested cancellation' if status=='CANCELLED' else None,cancelled_at=min(cin-timedelta(minutes=1),cutoff).isoformat() if status=='CANCELLED' else None))
    assert len({b['invoice_number'] for b in bookings})==len(bookings)
    assert all(not n['is_occupied'] or n['is_booked'] for n in nights)
    for name, records in [('guests',guests),('bookings',bookings),('booking_items',items),('booking_room_nights',nights)]:
        pd.DataFrame(records).to_csv(RAW_DATA_DIR/f'{name}.csv',index=False)
        print(f'{name}.csv: {len(records):,} records')
    print('Booking status distribution:')
    print(pd.DataFrame(bookings)['booking_status_id'].map({v['booking_status_id']:k for k,v in statuses.items()}).value_counts().to_string())
    print('Basic validation: PASSED')
    print('Booking data generated successfully!')


if __name__=='__main__':
    main()
