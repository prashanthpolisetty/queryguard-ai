CREATE TABLE IF NOT EXISTS disciplines (discipline_key smallint PRIMARY KEY, caption varchar(100));
CREATE TABLE IF NOT EXISTS cohorts (code varchar(10) PRIMARY KEY, discipline_key smallint, course_title varchar(80), seats_left smallint, tuition decimal(10,2), starts_on date);
CREATE TABLE IF NOT EXISTS handbook (subject text PRIMARY KEY, rule_text text);
INSERT INTO disciplines VALUES (11,'Science'),(20,'Arts') ON CONFLICT DO NOTHING;
INSERT INTO cohorts VALUES ('R8',11,'Robotics',7,6250,'2027-02-08'),('C9',20,'Ceramics',0,4200,'2027-01-16') ON CONFLICT DO NOTHING;
INSERT INTO handbook VALUES ('enrollment','Enrollment closes 2 days before the course begins.') ON CONFLICT DO NOTHING;
