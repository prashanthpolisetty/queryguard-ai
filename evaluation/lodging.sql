CREATE TABLE IF NOT EXISTS inns (inn_code text PRIMARY KEY, title text UNIQUE, town text);
CREATE TABLE IF NOT EXISTS suites (suite_no uuid PRIMARY KEY, inn_code text REFERENCES inns, label text, nightly_rate numeric(9,2), vacant boolean);
CREATE TABLE IF NOT EXISTS terms (topic text PRIMARY KEY, description text);
INSERT INTO inns VALUES ('AP','Alpine Lodge','Manali'),('BR','Brook House','Goa') ON CONFLICT DO NOTHING;
INSERT INTO suites VALUES ('00000000-0000-0000-0000-000000000001','AP','Cedar',3100.50,true),('00000000-0000-0000-0000-000000000002','BR','Lagoon',1800,false) ON CONFLICT DO NOTHING;
INSERT INTO terms VALUES ('cancellation','Cancel at least 72 hours before check-in for a full refund.') ON CONFLICT DO NOTHING;
