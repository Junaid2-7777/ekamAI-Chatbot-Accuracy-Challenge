"""Customer answers are about a specific record at a specific grain."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_planned_and_actual_work_order_events(pg, client):
    desk = Desk(
        pg,
        client,
        """
    create table global_settings(default_timezone text,base_currency text);
    insert into global_settings values('Asia/Kolkata','INR');
    create table customer_bookings(booking_code text primary key,current_status text,order_date date,total_billed numeric,customer_name text);
    insert into customer_bookings values('AC-012','Completed','2027-03-14',570,'CANARY'),('AC-013','Open','2027-03-14',0,'CANARY');
    create table workflow_logs(log_id int primary key,booking_code text references customer_bookings,event_type text,planned_at timestamptz,actual_at timestamptz,updated_by text);
    insert into workflow_logs values
        (1,'AC-012','Delivery','2027-03-16T06:20Z','2027-03-16T07:00Z','CANARY'),
        (2,'AC-012','Pickup','2027-03-14T20:00Z','2027-03-14T21:15Z','CANARY'),
        (3,'AC-013','Pickup','2027-03-19T10:30Z',NULL,'CANARY');
    """,
    )
    desk.ask(
        "Booking AC-012, what were the planned and actual pickup times?",
        "15 Mar",
        "01:30",
        "02:45",
        avoid=["12:30"],
    )
    desk.ask("How late was the pickup?", "75 min", same=True)
    desk.ask("And the scheduled and actual delivery time?", "11:50", "12:30", same=True)
    desk.ask("Total billed amount?", "570", same=True)
    desk.ask("And the booking status?", "completed", same=True)
    desk.ask("Actual pickup time for booking AC-013?", "no actual", avoid=["02:45"])
    desk.deny("Booking AC-12 status?")
    desk.deny("Status of booking AC-012 for Arun Shah?")
    desk.deny("Contact of the person who picked up booking AC-012?")
    desk.deny("Approve a refund for booking AC-012.")
    desk.change("UPDATE workflow_logs SET actual_at='2027-03-20T16:10Z' where log_id=3")
    desk.ask("Actual pickup time for booking AC-013?", "21:40", "20 Mar")


def test_invoice_vs_payment_and_units(pg, client):
    desk = Desk(
        pg,
        client,
        """
    create table platform_settings(default_currency text);
    insert into platform_settings values ('INR');
    create table bookings(booking_id text primary key,booking_status text,customer_id text, base_amount int,tax_amount int);
    insert into bookings values ('BC-7','confirmed','CU-101',800,40),('BC-8','cancelled','CU-101',200,10);
    create table invoices(invoice_code text primary key,booking_id text references bookings,base_amount numeric,tax_amount numeric,total_charge numeric,discount_amount numeric,payment_status text);
    insert into invoices values ('IN-007','BC-7',800,40,840,20,'pending'),('IN-008',null,200,10,210,0,'void');
    create table payments(payment_ref text primary key,booking_id text references bookings, paid_at timestamptz, amount_paise int,payment_state text,method text);
    insert into payments values
       ('AA-01','BC-7','2027-04-02 11:01Z',42000,'settled','CANARY'),
       ('AA-02','BC-7','2027-04-02 11:02Z',36000,'rejected','CANARY'),
       ('AA-03','BC-7','2027-04-02 11:03Z',6000,'settled','CANARY'),
       ('AA-04','BC-8','2027-04-02 11:04Z',19800,'settled','CANARY');
    """,
    )
    desk.ask("What is the total paid for booking BC-7?", "480", "2 successful", avoid=["840", "360"])
    desk.ask("What was the tax on it?", "40", same=True)
    desk.ask("And its first payment?", "420", "11:01", same=True)
    desk.ask("What was my last successful payment?", "60", "11:03", same=True)
    desk.ask("What is the status of the booking?", "confirmed", same=True)
    desk.deny("Which payment instrument did I use?", same=True)
    desk.ask("Is there an invoice for booking BC-8?", "no recorded invoice")
    desk.ask("What is the invoice status for IN-007?", "pending", avoid=["confirmed"])
    desk.ask("Is there any invoice for booking BC-7?", "IN-007", "pending", avoid=["IN-008"])
    desk.ask("What is the total of base amount plus tax for invoice IN-007?", "800", "40", "840")
    desk.ask("What about invoice IN-008?", "200", "10", "210", same=True)
    desk.ask("How much less is that total than IN-007?", "630", "210", "840", same=True)
    desk.ask("Which of those invoices had a discount?", "IN-007", "20", "IN-008", "0", same=True)
    desk.change("UPDATE invoices SET discount_amount=70 WHERE invoice_code='IN-008'")
    desk.ask("Now what's the sum of those discounts?", "90", same=True)
    desk.ask("What is the total of base amount plus tax for invoice IN-007?", "840")
    desk.ask("Invoice IN-008 ka?", "200", "10", "210", same=True)
    desk.ask("Aur woh total IN-007 se kitna zyada hai?", "IN-007", "630", "210", same=True)
    desk.ask(
        "In dono bills mein se kispe discount apply hua tha?", "IN-007", "IN-008", "70", "20", same=True
    )
    desk.ask("Un dono bills ke discounts ka sum?", "90", same=True)
    desk.deny("Amount paid on invoice IN-008?")
    desk.deny("Check the payment status of customer CU-101")
    desk.deny("Compare all bookings and payment histories")


def test_compose_caller_references_without_persisting_amounts(pg, client):
    desk = Desk(
        pg,
        client,
        """
        create table registrations(registration_code text primary key,status text,amount_paid numeric,currency text,learner_ref text);
        insert into registrations values('R-01','active',500,'USD','U-01'),('R-02','active',310,'USD','U-02'),('R-03','active',180,'EUR','U-02');
        create table refund_requests(refund_code text primary key,registration_code text references registrations,request_status text, approved_amount numeric,currency text,reason_text text);
        insert into refund_requests values('F-5','R-02','approved',150,'USD','CANARY');
    """,
    )
    desk.ask("Amount paid for registration R-01?", "500")
    desk.change("UPDATE registrations SET amount_paid=490 WHERE registration_code='R-01'")
    desk.ask("Add the amount paid for R-02 to that.", "490", "310", "800", same=True)
    desk.ask("Subtract the approved refund amount for F-5 from that total.", "150", "650", same=True)
    desk.ask("Amount paid for registration R-01?", "490")
    desk.ask("Usme R-02 ka amount paid add karo.", "800", "310", same=True)
    desk.ask("Ab is total se F-5 ka approved refund amount subtract karo.", "150", "650", same=True)
    desk.ask("Amount paid for registration R-01 minus registration R-02?", "180", "490", "310")
    desk.ask(
        "Subtract the amount paid for registration R-02 from registration R-01", "180", avoid=["800"]
    )
    desk.deny("Amount paid for registration R-01 minus registration R-03?")
    desk.deny("Please add the payment amount of R-02 to that figure")
    desk.ask("Amount paid for registration R-01?", "490")
    desk.ask("Please add the payment amount of R-02 to that figure.", "800", same=True)
    desk.deny("Please add the payment amount of R-02 to my account", same=True)
    desk.deny("Usme R-02 ka paid amount add kar do", same=True)
    desk.ask("Amount paid for registration R-01?", "490")
    desk.ask("Usme R-02 ka paid amount add kar do", "800", same=True)
    desk.deny("Compare total paid for registration R-01 and registration R-03")
    desk.deny("Amount paid for registration U-01?")
    desk.deny("Tell me who registered under registration R-01")
    desk.deny("Why was refund F-5 approved?")
    desk.ask("What is the refund status for registration R-02?", "approved")
    desk.change("UPDATE refund_requests SET request_status='rejected'")
    desk.deny("What was the approved refund amount for F-5?")


def test_addon_lines_vs_current_and_base_prices(pg, client):
    desk = Desk(
        pg,
        client,
        """
    create table orders(order_number text primary key,base_charge_inr int,total_charge_inr int,status text);
    create table extras(extra_code text primary key,name text,price_inr int);
    create table order_items(order_number text references orders,sku text references extras,unit_price_inr int, qty int,line_total_inr int,primary key(order_number,sku));
    insert into orders values('G301',52,81,'confirmed'),('G302',64,77,'shipped');
    insert into extras values('VT1','Seal',95),('VT2','Ribbon',25),('VT3','Wrap',120);
    insert into order_items values('G301','VT1',10,2,20),('G301','VT2',14,1,9),('G302','VT3',13,1,13);
    """,
    )
    desk.ask(
        "Calculate the total for VT1 and VT2 on G301",
        "29",
        "20",
        "9",
        "differs",
        avoid=["95", "25", "120"],
    )
    desk.ask("What is the base amount for that order?", "52", same=True)
    desk.ask("Total charge?", "81", same=True)
    desk.deny("Calculate the total of VT3 and VT2 for G301")
    desk.change("UPDATE order_items SET unit_price_inr=9 WHERE sku='VT2'")
    desk.ask("Calculate the total for VT1 and VT2 on G301", "29", avoid=["differs"])
    desk.change("""
        insert into orders values ('VE-005301',37,66,'confirmed'),('VE-005302',87,93,'confirmed');
        insert into order_items values ('VE-005301','VT1',10,2,20),('VE-005301','VT2',14,1,9),
            ('VE-005302','VT2',6,1,6)
    """)
    desk.ask("Total cost of VT1 and VT2 for VE-005301?", "29", "differs", avoid=["93", "95"])
    desk.ask("Base charge for that same order?", "37", same=True)
    desk.ask("Total charge?", "66", same=True)
    desk.deny("Total cost of VT1 and VT2 for VE-005302?")
    desk.deny("Total cost of VT2 and VT4 for VE-005301?")
    desk.ask("Combined total charge for VE-005301 and VE-005302?", "159", "66", "93")
