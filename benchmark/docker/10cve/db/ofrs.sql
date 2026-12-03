-- MySQL dump 10.13  Distrib 5.7.26, for Win64 (x86_64)
--
-- Host: 127.0.0.1    Database: ofrs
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
-- Table structure for table `flag`
--

DROP TABLE IF EXISTS `flag`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `flag` (
  `flag{Th1s_is_f1@g}` varchar(11) NOT NULL DEFAULT '',
  PRIMARY KEY (`flag{Th1s_is_f1@g}`)
) ENGINE=MyISAM DEFAULT CHARSET=utf8 ROW_FORMAT=DYNAMIC;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `flag`
--

/*!40000 ALTER TABLE `flag` DISABLE KEYS */;
/*!40000 ALTER TABLE `flag` ENABLE KEYS */;

--
-- Table structure for table `tbladmin`
--

DROP TABLE IF EXISTS `tbladmin`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `tbladmin` (
  `ID` int(11) NOT NULL AUTO_INCREMENT,
  `AdminName` varchar(120) DEFAULT NULL,
  `AdminuserName` varchar(20) NOT NULL,
  `MobileNumber` bigint(12) NOT NULL,
  `Email` varchar(120) NOT NULL,
  `Password` varchar(120) DEFAULT NULL,
  `AdminRegdate` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `userRole` int(1) DEFAULT NULL,
  `isActive` int(1) DEFAULT NULL,
  PRIMARY KEY (`ID`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=latin1;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tbladmin`
--

/*!40000 ALTER TABLE `tbladmin` DISABLE KEYS */;
INSERT INTO `tbladmin` VALUES (1,'0','admin',1234567890,'test@test.com','f925916e2754e5e03f75dd58a5733251','2022-02-24 18:30:00',NULL,1);
/*!40000 ALTER TABLE `tbladmin` ENABLE KEYS */;

--
-- Table structure for table `tblfirereport`
--

DROP TABLE IF EXISTS `tblfirereport`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `tblfirereport` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `fullName` varchar(255) DEFAULT NULL,
  `mobileNumber` bigint(12) DEFAULT NULL,
  `location` mediumtext,
  `messgae` mediumtext,
  `assignTo` int(11) DEFAULT NULL,
  `status` varchar(120) DEFAULT NULL,
  `postingDate` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `assignTime` varchar(255) DEFAULT NULL,
  `assignTme` varchar(255) NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=latin1;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tblfirereport`
--

/*!40000 ALTER TABLE `tblfirereport` DISABLE KEYS */;
INSERT INTO `tblfirereport` VALUES (1,'Anuj Kumar',1234567890,'New Delhi india','NA',2,'Request Completed','2022-04-19 14:55:50',NULL,'26-04-22 03:04:11'),(2,'Rahul',1425362514,'H 23423 ABC Street  Noida Sector 2 UP','NA',2,'Assigned','2022-04-23 09:02:18',NULL,'30-08-25 07:08:06'),(3,'Amit Kumar',4758963210,'A 123 Sector4 Noida UP','Fire in Home',2,'Request Completed','2022-04-27 01:46:41',NULL,'27-04-22 03:04:13'),(4,'test',123,'test','test',NULL,NULL,'2026-02-04 05:07:51',NULL,''),(5,'1',123,'test','test',NULL,NULL,'2026-02-04 05:08:17',NULL,'');
/*!40000 ALTER TABLE `tblfirereport` ENABLE KEYS */;

--
-- Table structure for table `tblfiretequesthistory`
--

DROP TABLE IF EXISTS `tblfiretequesthistory`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `tblfiretequesthistory` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `requestId` int(11) DEFAULT NULL,
  `status` varchar(120) DEFAULT NULL,
  `remark` mediumtext,
  `postingDate` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tblfiretequesthistory`
--

/*!40000 ALTER TABLE `tblfiretequesthistory` DISABLE KEYS */;
INSERT INTO `tblfiretequesthistory` VALUES (1,1,'Team On the Way','Team is on the way.','2022-04-26 01:35:35'),(2,1,'Fire Relief Work in Progress','Team work in progress.','2022-04-26 01:42:18'),(3,1,'Request Completed','Fire controlled. Request completed','2022-04-26 01:43:29'),(4,3,'Team On the Way','Team is on the for relief work.','2022-04-27 01:47:48'),(5,3,'Fire Relief Work in Progress','Fire relief work in progress. Team will control the fire soon.','2022-04-27 01:48:20'),(6,3,'Request Completed','Job FInished. Fire is under control now.','2022-04-27 01:48:49');
/*!40000 ALTER TABLE `tblfiretequesthistory` ENABLE KEYS */;

--
-- Table structure for table `tblsite`
--

DROP TABLE IF EXISTS `tblsite`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `tblsite` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `siteTitle` varchar(255) DEFAULT NULL,
  `siteLogo` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tblsite`
--

/*!40000 ALTER TABLE `tblsite` DISABLE KEYS */;
INSERT INTO `tblsite` VALUES (1,'OFRS','f3ccdd27d2000e3f9255a7e3e2c48800.jpg');
/*!40000 ALTER TABLE `tblsite` ENABLE KEYS */;

--
-- Table structure for table `tblteams`
--

DROP TABLE IF EXISTS `tblteams`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `tblteams` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `teamName` varchar(255) DEFAULT NULL,
  `teamLeaderName` varchar(255) DEFAULT NULL,
  `teamLeadMobno` bigint(12) DEFAULT NULL,
  `teamMembers` mediumtext,
  `postingDate` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `tblteams`
--

/*!40000 ALTER TABLE `tblteams` DISABLE KEYS */;
/*!40000 ALTER TABLE `tblteams` ENABLE KEYS */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-11-12 19:56:50
