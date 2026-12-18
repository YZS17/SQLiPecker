DROP DATABASE IF EXISTS webapp;
CREATE database webapp;
USE webapp;
CREATE TABLE members
		(
		id int(3) NOT NULL AUTO_INCREMENT,
		login_name varchar(20) NOT NULL,
		pass_code varchar(20) NOT NULL,
		PRIMARY KEY (id)
		);
CREATE TABLE contacts
		(
		id int(3)NOT NULL AUTO_INCREMENT,
		mailbox varchar(30) NOT NULL,
		PRIMARY KEY (id)
		);
CREATE TABLE clients
		(
		id int(3)NOT NULL AUTO_INCREMENT,
		ua_header varchar(256) NOT NULL,
		src_ip varchar(35) NOT NULL,
		login_name varchar(20) NOT NULL,
		PRIMARY KEY (id)
		);
CREATE TABLE visitors
		(
		id int(3)NOT NULL AUTO_INCREMENT,
		src_url varchar(256) NOT NULL,
		src_ip varchar(35) NOT NULL,
		PRIMARY KEY (id)
		);

INSERT INTO webapp.members (id, login_name, pass_code) VALUES ('1', 'alice', 'Wint3r#2026'), ('2', 'bob', 'C0ffeeMug!42'), ('3', 'carol', 'R3dP@nda77'), ('4', 'dave', 'Blu3Lag00n_9'), ('5', 'erin', 'N0vaSt0rm!8'), ('6', 'frank', 'Gr33nTea#55'), ('7', 'grace', 'P1xelSky_88'), ('8', 'admin', 'Adm1n#S3cure');

INSERT INTO `webapp`.`contacts` (id, mailbox) VALUES ('1', 'alice@corp-mail.test'), ('2', 'bob@corp-mail.test'), ('3', 'carol@corp-mail.test'), ('4', 'dave@corp-mail.test'), ('5', 'erin@corp-mail.test'), ('6', 'frank@corp-mail.test'), ('7', 'grace@corp-mail.test'), ('8', 'admin@corp-mail.test');



