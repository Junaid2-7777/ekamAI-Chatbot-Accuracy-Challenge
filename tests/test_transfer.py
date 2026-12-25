"""HTTP versions of the database counterexamples in docs/research/12."""

import httpx
import pytest

from evaluation.http import chat, connect

pytestmark = pytest.mark.postgres


@pytest.fixture
def client(live):
    with httpx.Client(base_url=live.origin, timeout=60, trust_env=False) as c:
        yield c


def fixture(pg, client, statements):
    db = pg.database()
    with db.owner() as c:
        c.execute(statements)
    db.grant()
    return db, connect(client, db)


def answer(client, h, question, *facts, avoid=(), session="reuse"):
    body = chat(client, h, session, question)
    assert not body["handoff"], question
    s = body["answer"].casefold().replace(",", "")
    assert all(f.casefold() in s for f in facts), s
    assert not any(f.casefold() in s for f in avoid), s
    return s


def test_last_successful_event_on_composite_subject(pg, client):
    db, h = fixture(
        pg,
        client,
        """
    CREATE TABLE memberships (ref text, branch text, seats int, renewal date, current_paise int,
                              primary key(branch,ref));
    CREATE TABLE bills(bill int primary key,ref text,branch text,due date,paid_at timestamptz,
                       paid_paise int,state text,foreign key(branch,ref) references memberships(branch,ref));
    INSERT INTO memberships VALUES('A07','East',4,'2027-02-01',120000),('A07','West',4,'2027-03-01',99000);
    INSERT INTO bills VALUES
    (1,'A07','East','2026-12-18','2026-12-15 05:00+00',85000,'paid'),
    (2,'A07','East','2026-12-16','2026-12-16 07:00+00',89125,'paid'),
    (3,'A07','East','2027-01-18',NULL,NULL,'pending'),
    (4,'A07','West','2026-12-17','2026-12-17 07:00+00',140000,'paid');
    """,
    )
    assert chat(client, h, "blank", "When was the last payment for A07?")["handoff"]
    q = "Last successful payment on East A07?"
    start = answer(client, h, q, "₹891.25", "16 Dec 2026", avoid=["1400", "850", "1200"])
    answer(client, h, "How many seats does it have?", "4 seats")
    with db.owner() as c:
        c.execute("UPDATE memberships SET seats=7,current_paise=155000 WHERE branch='East'")
    answer(client, h, "How many seats does it have?", "7 seats")
    assert answer(client, h, q) == start
    answer(client, h, "And when is the renewal?", "1 feb 2027", avoid=["1 mar"])
    answer(client, h, "Last payment for West A07?", "1400", "17 Dec", session="west")
    with db.owner() as c:
        c.execute("UPDATE bills SET paid_at='2026-12-16 07:00+00' WHERE bill=1")
    assert chat(client, h, "tie", q)["handoff"]
    assert chat(client, h, "leading", "Last successful payment on East A7?")["handoff"]


def test_local_day_capacity_and_ties(pg, client):
    db, h = fixture(
        pg,
        client,
        """
    CREATE TABLE sailings (route text,trip int primary key,starts timestamptz,fare numeric(8,2),
                         seats int,cancelled boolean);
    INSERT INTO sailings VALUES
    ('D',6,'2027-01-07 18:30+00',65,4,false),
    ('D',5,'2027-01-07 07:00+00',90,4,true),
    ('D',4,'2027-01-07 06:00+00',80,1,false),
    ('D',3,'2027-01-07 05:00+00',100,3,false),
    ('D',2,'2027-01-06 18:30+00',100,2,false),
    ('D',1,'2027-01-06 18:29+00',50,4,false);
    CREATE TABLE terms(route text primary key,timezone text,basis text);
    INSERT INTO terms VALUES('D','Asia/Kolkata','per passenger');
    """,
    )
    q = "Cheapest sailing on route D for 2 passengers on 7 January 2027?"
    answer(client, h, q, "00:00", "10:30", "200", "7 Jan", avoid=["23:59", "₹", "11:30"])
    answer(client, h, "3 passengers?", "10:30", "300", avoid=["00:00"])
    with db.owner() as c:
        c.execute("UPDATE sailings SET seats=1 WHERE trip=2")
    answer(client, h, q, "10:30", "200", avoid=["00:00"])
    with db.owner() as c:
        c.execute("UPDATE sailings SET seats=2 WHERE trip=2")
        c.execute("DELETE FROM terms")
    assert chat(client, h, "no_terms", q)["handoff"]


def test_zero_unknown_missing_and_incomplete_total(pg, client):
    db, h = fixture(
        pg,
        client,
        """
    CREATE TABLE labs(lab text primary key);
    CREATE TABLE tests (lab text references labs,code text,slots int,primary key(lab,code));
    INSERT INTO labs VALUES('A'),('B'),('C'),('D'),('E');
    INSERT INTO tests VALUES('A','T',0),('B','T',NULL),('C','U',9),('D','T',2),('E','T',1),('E','U',NULL);
    """,
    )

    def question(place):
        return f"How many slots are left for test T in lab {place}?"

    answer(client, h, question("A"), "0", "T")
    assert chat(client, h, "b", question("B"))["handoff"]
    assert chat(client, h, "c", question("C"))["handoff"]
    answer(client, h, question("D"), "2", "T")
    answer(client, h, question("E"), "1", "T")
    total = "Total available slots for all tests in lab E?"
    assert chat(client, h, "missing", total)["handoff"]
    with db.owner() as c:
        c.execute("UPDATE tests SET slots=5 WHERE lab='E' AND code='U'")
    answer(client, h, total, "6 slots", session="total")
    with db.owner() as c:
        c.execute("UPDATE tests SET slots=NULL WHERE lab='A' AND code='T'")
    assert chat(client, h, "changed", question("A"))["handoff"]


def test_unfamiliar_labels_undeclared_edge_and_competing_prices(pg, client):
    db, h = fixture(
        pg,
        client,
        """
    CREATE TABLE "Offerings" ("OfferingId" int PRIMARY KEY,"DisplayName" text, "ItemType" text,
                               "IsActive" boolean, "InternalNotes" text);
    CREATE TABLE "Options" ("Code" text PRIMARY KEY,"OfferingId" int, "Size" text, "SellingPrice" numeric,
                            "ListPrice" numeric, "IsSellable" bool, currency text, "SupplierCost" int);
    INSERT INTO "Offerings" VALUES(15,'Pine Bottle','Bottle',true,'PRIVATE_CANARY'),
    (16,'Oak Bottle','Bottle',true,'PRIVATE_CANARY'),(17,'Red Bottle','Bottle',false,'PRIVATE_CANARY');
    INSERT INTO "Options" VALUES('Z04',15,'Large',127.50,151,true,'USD',2),
    ('Z05',16,'Large',127.50,141,true,'USD',4),('Z06',17,'Large',31,151,true,'USD',3),
    ('Z01',15,'Small',20,62,false,'USD',1);
    """,
    )
    q = "What is your cheapest bottle?"
    answer(client, h, q, "pine", "oak", "127.5", "US$", avoid=["red", "31", "private", "62"])
    with db.owner() as c:
        c.execute('UPDATE "Options" SET "SellingPrice"=139 WHERE "Code"=\'Z05\'')
    answer(client, h, q, "pine", "127.5", avoid=["oak", "red"])
    with db.owner() as c:
        c.execute('UPDATE "Options" SET "SellingPrice"=NULL WHERE "Code"=\'Z05\'')
    assert chat(client, h, "null", q)["handoff"]
