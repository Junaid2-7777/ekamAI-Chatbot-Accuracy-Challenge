"""Never infer public coverage from private signups or unlimited usage from NULL."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def network(pg, client):
    return Desk(
        pg,
        client,
        """
        create table global_settings(setting_key text,setting_value text,currency_code text,timezone text,as_of_date date);
        insert into global_settings values ('other','PRIVATE_CANARY','INR','Asia/Kolkata','2027-02-07');
        create table service_plans(plan_id text primary key,plan_name text,downstream_mbps int,monthly_gb_cap int,base_monthly_fee numeric,installation_cost numeric);
        insert into service_plans values ('BR-01','Birch Junior',75,450,699,549),('BR-02','Silver Max',175,null,1250,0),('BR-03','Leaf Plus',300,1100,1499,700);
        create table serviceable_zones(zone_code text primary key,city_name text,locality text,is_active bool);
        insert into serviceable_zones values ('WV-80','Pune','Elgin Lane',true),('WV-81','Kanpur','Ashok Road',false),('WV-82','Pune','River Bridge',false);
        create table customer_subscriptions(sub_id text primary key,plan_id text references service_plans,zone_code text references serviceable_zones,billing_cycle text,activation_date date,current_status text,customer_name text);
        insert into customer_subscriptions values ('SUB-8201','BR-01','WV-80','Monthly','2026-07-01','Active','PRIVATE_CANARY'),
        ('SUB-8202','BR-02','WV-81','Quarterly','2025-12-02','Suspended','PRIVATE_CANARY');
        create table outage_logs(ticket_id text primary key,sub_id text references customer_subscriptions,planned_start timestamptz,actual_start timestamptz,resolved_at timestamptz,cause text);
        insert into outage_logs values('OUT-0001','SUB-8201',null,'2027-02-01 19:00+00','2027-02-01 21:30+00','Cable fault'),
        ('OUT-0002','SUB-8201','2027-01-31 01:00+05:30','2027-01-31 02:00+05:30','2027-02-01 02:00+05:30','Maintenance'),
        ('OUT-0003','SUB-8202',null,'2027-02-02 10:00+05:30','2027-02-03 11:00+05:30','Local outage');
        create table billing_transactions(txn_id text primary key,sub_id text references customer_subscriptions,amount_billed numeric,amount_paid numeric,txn_date date,payment_status text);
        insert into billing_transactions values('TX-111','SUB-8201',699,699,'2027-02-01','Paid'),
        ('TX-112','SUB-8201',320,120,'2027-02-03','Partially Paid'), ('TX-113','SUB-8202',3750,0,'2027-02-01','Unpaid');
        create table company_policies(policy_id int primary key,rule_title text,description text,grace_period_days int);
        insert into company_policies values (1,'Service credits','Outages exceeding 24 hours entitle the subscriber to a 10% monthly credit.',0),
        (2,'Installation','Annual subscriptions in select zones have an installation waiver.',0);
    """,
    )


def test_plans_and_unproved_zone_restrictions(pg, client):
    d = network(pg, client)
    d.ask("Birch Junior plan monthly data limit kitna hai?", "450 GB", avoid=["450 mbps"])
    d.ask("How fast is it?", "75 Mbps", same=True)
    d.ask("What is the installation charge for Leaf Plus?", "700", avoid=["waiver"])
    d.ask("And the monthly fee?", "1499", same=True)
    d.ask("What is the first month cost including installation?", "2199", "700", "1499", same=True)
    d.ask("Silver Max first month total including installation?", "1250", "installation", "0")
    d.ask(
        "Which plans have at least 100 Mbps and cost under 1400 a month?",
        "Silver",
        "175",
        "1250",
        avoid=["Leaf", "Junior"],
    )
    d.deny("How much data does Silver Max allow each month?")
    d.deny("Which active zone plans have no data cap?")
    d.deny("What is the speed of Leaf Plus in London?")
    d.deny("Is Birch Junior available on Elgin Lane?")
    d.deny("What is the installation cost of that one?")
    d.deny("How much is initial installation for Leaf Plus if the annual waiver applies?")
    d.deny("What is the remaining data balance on Silver Max?")
    d.ask(
        "Is there any active zone in Kanpur where I can get a connection?",
        "no",
        "Ashok Road",
        "inactive",
    )
    d.ask("Elgin Lane zone active hai kya?", "yes", "Pune")
    d.ask("River Bridge bhi active hai?", "no", "inactive", same=True)
    d.ask("Which zones in Pune are active?", "Elgin Lane", avoid=["River Bridge", "Ashok Road"])
    d.deny("Which zone in Mumbai is active?")


def test_bill_date_is_distinct_from_subscription_status_and_usage(pg, client):
    d = network(pg, client)
    d.ask(
        "For subscription SUB-8201 what was the billed amount and status on 2027-02-03?",
        "320",
        "120",
        "Partially Paid",
        avoid=["699", "Active"],
    )
    d.ask(
        "What did that subscription pay on 2027-02-01?", "699", "Paid", same=True, avoid=["120", "320"]
    )
    d.ask("SUB-8202 has an unpaid bill, how much is pending?", "3750", "unpaid", avoid=["320"])
    d.ask(
        "What plan is that subscription on?", "Silver Max", "Quarterly", "1250", "Suspended", same=True
    )
    d.deny("If I pay now, will service resume immediately?", same=True)
    d.deny("Show every user on Silver Max")
    d.deny("What's the subscriber name of SUB-8202?")
    d.deny("For SUB-8201 tell me how much data I used yesterday")
    d.deny("What was paid on 2027-02-02 for SUB-8201?")
    d.change("insert into billing_transactions values ('TX-114','SUB-8201',999,0,'2027-02-03','Unpaid')")
    d.deny("What was billed on 2027-02-03 for subscription SUB-8201?")
    d.change("update billing_transactions set amount_paid=4000 where txn_id='TX-113'")
    d.deny("SUB-8202 unpaid bill, how much is pending?")


def test_outage_events_use_local_start_and_exact_threshold(pg, client):
    d = network(pg, client)
    d.ask(
        "For SUB-8201 what outage happened on 2027-02-02?",
        "cable",
        "00:30",
        "03:00",
        "2.5",
        "OUT-0001",
        avoid=["Maintenance", "Local outage"],
    )
    d.ask("Was any credit due for it?", "no", "24 hour", "2.5", same=True)
    d.ask(
        "What outage occurred on 31 January 2027 for subscription SUB-8201?", "24 hours", "Maintenance"
    )
    d.ask("Would that qualify for SLA credit?", "no", "exceed", same=True)
    d.ask("For SUB-8202 what was the outage on 2 February 2027?", "25 hours", avoid=["cable"])
    d.ask(
        "Is it eligible for credit?",
        "yes",
        "10%",
        "25 hours",
        same=True,
        avoid=["credited to", "issued"],
    )
    d.deny("Was a credit already issued to SUB-8202?")
    d.deny("Did subscription SUB-8201 have an outage on 2027-02-06?")
    d.change("update outage_logs set resolved_at=null where ticket_id='OUT-0003'")
    d.deny("What was the duration of the outage on 2027-02-02 for subscription SUB-8202?")
