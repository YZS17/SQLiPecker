<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN" "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
<meta http-equiv="Content-Type" content="text/html; charset=utf-8" />
<title>SETUP DB</title>
</head>

<body bgcolor="#000000">

<div style=" margin-top:20px;color:#FFF; font-size:24px; text-align:center"> 
Welcome&nbsp;&nbsp;&nbsp;
<font color="#FF0000"> Admin </font>
<br>
</div>

<div style=" margin-top:10px;color:#FFF; font-size:23px; text-align:left">
<font size="3" color="#FFFF00">
SETTING UP THE DATABASE SCHEMA AND POPULATING DATA IN TABLES:
<br><br> 


<?php
//including the Mysql connect parameters.
include("../sql-connections/db-creds.inc");




$con = mysql_connect($host,$dbuser,$dbpass);
if (!$con)
  {
  die('[*]...................Could not connect to DB, check the creds in db-creds.inc: ' . mysql_error());
  }




//@mysql_select_db('mysql',$con)	
	
//purging Old Database	
	$sql="DROP DATABASE IF EXISTS webapp";
	if (mysql_query($sql))
		{echo "[*]...................Old database 'SECURITY' purged if exists"; echo "<br><br>\n";}
	else 
		{echo "[*]...................Error purging database: " . mysql_error(); echo "<br><br>\n";}


//Creating new database webapp
	$sql="CREATE database `webapp` CHARACTER SET `gbk` ";
	if (mysql_query($sql))
		{echo "[*]...................Creating New database 'SECURITY' successfully";echo "<br><br>\n";}
	else 
		{echo "[*]...................Error creating database: " . mysql_error();echo "<br><br>\n";}

//creating table members
$sql="CREATE TABLE webapp.members (id int(3) NOT NULL AUTO_INCREMENT, login_name varchar(20) NOT NULL, pass_code varchar(20) NOT NULL, PRIMARY KEY (id))";
	if (mysql_query($sql))
		{echo "[*]...................Creating New Table 'members' successfully";echo "<br><br>\n";}
	else 
		{echo "[*]...................Error creating Table: " . mysql_error();echo "<br><br>\n";}


//creating table contacts
$sql="CREATE TABLE webapp.contacts
		(
		id int(3)NOT NULL AUTO_INCREMENT,
		mailbox varchar(30) NOT NULL,
		PRIMARY KEY (id)
		)";
	if (mysql_query($sql))
		{echo "[*]...................Creating New Table 'contacts' successfully"; echo "<br><br>\n";}
	else 
		{echo "[*]...................Error creating Table: " . mysql_error();echo "<br><br>\n";}



//creating table clients
$sql="CREATE TABLE webapp.clients
		(
		id int(3)NOT NULL AUTO_INCREMENT,
		ua_header varchar(256) NOT NULL,
		src_ip varchar(35) NOT NULL,
		login_name varchar(20) NOT NULL,
		PRIMARY KEY (id)
		)";
	if (mysql_query($sql))
		{echo "[*]...................Creating New Table 'clients' successfully";echo "<br><br>\n";}
	else 
		{echo "[*]...................Error creating Table: " . mysql_error();echo "<br><br>\n";}


//creating table visitors
$sql="CREATE TABLE webapp.visitors
		(
		id int(3)NOT NULL AUTO_INCREMENT,
		src_url varchar(256) NOT NULL,
		src_ip varchar(35) NOT NULL,
		PRIMARY KEY (id)
		)";
	if (mysql_query($sql))
		{echo "[*]...................Creating New Table 'visitors' successfully";echo "<br><br>\n";}
	else 
		{echo "[*]...................Error creating Table: " . mysql_error();echo "<br><br>\n";}







//inserting data
$sql="INSERT INTO webapp.members (id, login_name, pass_code) VALUES ('1', 'alice', 'Wint3r#2026'), ('2', 'bob', 'C0ffeeMug!42'), ('3', 'carol', 'R3dP@nda77'), ('4', 'dave', 'Blu3Lag00n_9'), ('5', 'erin', 'N0vaSt0rm!8'), ('6', 'frank', 'Gr33nTea#55'), ('7', 'grace', 'P1xelSky_88'), ('8', 'admin', 'Adm1n#S3cure'), ('9', 'heidi', 'T3alL1ght@7'), ('10', 'ivan', 'C0baltSky_2'), ('11', 'judy', 'V10letDawn!3'), ('12', 'karl', 'AmberFlame#4'), ('14', 'liam', 'S1lverMist_5')";
	if (mysql_query($sql))
		{echo "[*]...................Inserted data correctly into table 'members'";echo "<br><br>\n";}
	else 
		{echo "[*]...................Error inserting data: " . mysql_error();echo "<br><br>\n";}



//inserting data
$sql="INSERT INTO `webapp`.`contacts` (id, mailbox) VALUES ('1', 'alice@corp-mail.test'), ('2', 'bob@corp-mail.test'), ('3', 'carol@corp-mail.test'), ('4', 'dave@corp-mail.test'), ('5', 'erin@corp-mail.test'), ('6', 'frank@corp-mail.test'), ('7', 'grace@corp-mail.test'), ('8', 'admin@corp-mail.test')";
	if (mysql_query($sql))
		{echo "[*]...................Inserted data correctly  into table 'contacts'";echo "<br><br>\n";}
	else 
		{echo "[*]...................Error inserting data: " . mysql_error();echo "<br><br>\n";}




//CREATE TABLE webapp.search (id int(3) NOT NULL AUTO_INCREMENT, search varchar(20) NOT NULL, PRIMARY KEY (id));
//INSERT INTO `webapp`.`search` (search) VALUES ( 'alice@corp-mail.test'), ('bob@corp-mail.test'), ('carol@corp-mail.test'), ( 'dave@corp-mail.test'), ( 'erin@corp-mail.test'), ( 'frank@corp-mail.test'), ( 'grace@corp-mail.test'), ( 'admin@corp-mail.test')"; 

//including the Challenges DB creation file.
include("../sql-connections/setup-db-challenge.php");
?>


</font>
</div>
</body>
</html>
