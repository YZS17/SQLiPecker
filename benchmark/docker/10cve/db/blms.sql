-- MySQL dump 10.13  Distrib 5.7.26, for Win64 (x86_64)
--
-- Host: 127.0.0.1    Database: blms
-- ------------------------------------------------------
-- Server version	5.7.26

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `tblassignlocker`
--

DROP TABLE IF EXISTS `tblassignlocker`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `tblassignlocker` (
  `ID` int(10) NOT NULL AUTO_INCREMENT,
  `FullName` varchar(250) DEFAULT NULL,
  `Email` varchar(250) DEFAULT NULL,
  `MobileNumber` bigint(11) DEFAULT NULL,
  `CompleteAddress` mediumtext,
  `Occupation` varchar(250) DEFAULT NULL,
  `LockerSize` int(10) DEFAULT NULL,
  `LockerNumber` int(10) DEFAULT NULL,
  `KeyNumber` int(10) DEFAULT NULL,
  `Instructions` mediumtext,
  `NomineeName` varchar(250) DEFAULT NULL,
  `Relationwithnominee` varchar(250) DEFAULT NULL,
  `ValuableDetails` mediumtext,
  `IDcard` varchar(250) DEFAULT NULL,
  `IDproof` varchar(250) DEFAULT NULL,
  `Photo` varchar(250) DEFAULT NULL,
  `Status` int(5) DEFAULT NULL,
  `LockerAssigndate` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`ID`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=latin1;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tblassignlocker`
--

/*!40000 ALTER TABLE `tblassignlocker` DISABLE KEYS */;
INSERT INTO `tblassignlocker` VALUES (1,'Akash Chaturvedi','aka@gmail.com',1234567896,'Block No-886, Noorpur Madya Pradesh','Government Employee ',6,123456,1234561,'yeiuwyduiewyiwurfyeuiyiurey','Hema Chaturvedi','Spouse','Jewelry of Gold\r\n1. Gold Bangles(4)\r\n2. 4 Set Earings\r\n3. Gold Biscuit\r\n','Aadhar Card','ad04ad2d96ae326a9ca9de47d9e2fc741669729344.jpg','ecebbecf28c2692aeb021597fbddb1741669729344.jpg',1,'2022-11-29 13:42:24'),(2,'Rajesh Singh','raj@gmail.com',5646545645,'G-123, Gyan Sagar Apartment Lodhi Road New Delhi','Business',7,123455,1234551,'gjhgjhgjhghjghjgtuytut','Rahul','Son','Documents of House and Companies\r\n','Aadhar Card','ad04ad2d96ae326a9ca9de47d9e2fc741669731986.jpg','00c2b7ca54d5e300f9153ab1b75f941d1669731986.jpg',1,'2022-11-29 14:26:26'),(3,'Amit Kumar','amit12@gmail.com',1231233210,'A 1234 XYZ Street Mayur Vihar New Delhi 110092','Software Developer',7,789456,142536,'NA','Garima Singh','Spouse','Gold, Property Docs','Aadhar Card','8a008d88e22b011992a9e63145dbe9821669857238.pdf','ad04ad2d96ae326a9ca9de47d9e2fc741669857238.jpg',1,'2022-12-01 01:13:58');
/*!40000 ALTER TABLE `tblassignlocker` ENABLE KEYS */;

--
-- Table structure for table `tblbanker`
--

DROP TABLE IF EXISTS `tblbanker`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `tblbanker` (
  `ID` int(11) NOT NULL AUTO_INCREMENT,
  `AdminName` varchar(120) DEFAULT NULL,
  `AdminuserName` varchar(20) DEFAULT NULL,
  `MobileNumber` bigint(10) DEFAULT NULL,
  `Email` varchar(120) DEFAULT NULL,
  `Password` varchar(120) DEFAULT NULL,
  `AdminRegdate` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `UserType` int(1) DEFAULT NULL,
  PRIMARY KEY (`ID`)
) ENGINE=InnoDB AUTO_INCREMENT=8 DEFAULT CHARSET=latin1;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tblbanker`
--

/*!40000 ALTER TABLE `tblbanker` DISABLE KEYS */;
INSERT INTO `tblbanker` VALUES (2,'Bank Head','admin',1234596321,'bank1@gmail.com','f925916e2754e5e03f75dd58a5733251','2022-11-29 18:30:00',1),(3,'Anuj kumar','akr305',1234567891,'ak@gmail.com','f925916e2754e5e03f75dd58a5733251','2022-11-29 18:30:00',0),(7,'John Doe','test12',1425362514,'jd12@test.com','f925916e2754e5e03f75dd58a5733251','2022-12-01 01:11:04',0);
/*!40000 ALTER TABLE `tblbanker` ENABLE KEYS */;

--
-- Table structure for table `tbllockertype`
--

DROP TABLE IF EXISTS `tbllockertype`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `tbllockertype` (
  `ID` int(5) NOT NULL AUTO_INCREMENT,
  `SizeofLocker` varchar(50) DEFAULT NULL,
  `Priceoflocker` decimal(10,0) DEFAULT NULL,
  `CreationDate` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`ID`)
) ENGINE=InnoDB AUTO_INCREMENT=10 DEFAULT CHARSET=latin1;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tbllockertype`
--

/*!40000 ALTER TABLE `tbllockertype` DISABLE KEYS */;
INSERT INTO `tbllockertype` VALUES (6,'Small',11000,'2022-11-29 07:35:47'),(7,'Medium',12000,'2022-11-29 07:35:59'),(8,'Large',15000,'2022-11-29 07:36:07'),(9,'Xtra Large',20000,'2022-11-29 07:36:19');
/*!40000 ALTER TABLE `tbllockertype` ENABLE KEYS */;

--
-- Table structure for table `tblpage`
--

DROP TABLE IF EXISTS `tblpage`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `tblpage` (
  `ID` int(10) NOT NULL AUTO_INCREMENT,
  `PageType` varchar(200) DEFAULT NULL,
  `PageTitle` mediumtext,
  `PageDescription` mediumtext,
  `Email` varchar(200) DEFAULT NULL,
  `MobileNumber` bigint(10) DEFAULT NULL,
  `UpdationDate` date DEFAULT NULL,
  `Timing` varchar(200) NOT NULL,
  PRIMARY KEY (`ID`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=latin1;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tblpage`
--

/*!40000 ALTER TABLE `tblpage` DISABLE KEYS */;
INSERT INTO `tblpage` VALUES (1,'aboutus','About Us','<div><font color=\"#202124\" face=\"arial, sans-serif\"><b>Our mission declares our purpose of existence as a company and our objectives.</b></font></div><div><font color=\"#202124\" face=\"arial, sans-serif\"><b><br></b></font></div><div><font color=\"#202124\" face=\"arial, sans-serif\"><b>To give every customer much more than what he/she asks for in terms of quality, selection, value for money and customer service, by understanding local tastes and preferences and innovating constantly to eventually provide an unmatched experience in jewellery shopping.</b></font></div>',NULL,NULL,NULL,''),(2,'contactus','Contact Us','890,Sector 62, Gyan Sarovar, GAIL Noida(Delhi/NCR)','info@gmail.com',7896541239,NULL,'10:30 am to 7:30 pm');
/*!40000 ALTER TABLE `tblpage` ENABLE KEYS */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-11-12 19:56:48
