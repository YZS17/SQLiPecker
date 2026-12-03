-- MySQL dump 10.13  Distrib 5.7.26, for Win64 (x86_64)
--
-- Host: 127.0.0.1    Database: buzz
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
-- Table structure for table `posts`
--

DROP TABLE IF EXISTS `posts`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `posts` (
  `id` int(4) NOT NULL AUTO_INCREMENT,
  `title` varchar(225) NOT NULL,
  `author` varchar(225) NOT NULL,
  `postdate` date NOT NULL,
  `image` text NOT NULL,
  `content` text NOT NULL,
  `updated_on` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `status` varchar(225) NOT NULL,
  `tag` varchar(300) NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=MyISAM AUTO_INCREMENT=37 DEFAULT CHARSET=latin1;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `posts`
--

/*!40000 ALTER TABLE `posts` DISABLE KEYS */;
INSERT INTO `posts` VALUES (35,'Top brands Amazon, Foodpanda, Vodafone, HUL under fire for wrong ads','admin','2017-07-06','996068.jpg','The names of leading brands such as FMCG giant HUL, e-retail behemoth Amazon India, Godrej Consumer Products and telecom major Vodafone figure on the latest ASCI list of companies against which complaints of consumers have been upheld for misleading ads.\r\nAccording to the list released by the Advertising Standard Council Of India (ASCI) on Tuesday there were as many as 130 advertisements across segments such as healthcare, education, telecom, food &amp; beverages and personal care which were found to be misleading. A total of 199 complaints were received by the ad watchdog.\r\n&nbsp;\r\nFMCG giant Hindustan Unilever Limited was found to be at fault regarding its &#34;Pepsodent Germi Check&#39;&#39; advertisement showing frequent consumption of sugary food such as laddoos, ice cream and chocolates by children with a voice over stating, &#34;jahan lagataar 12 mahiney sweet eating ho, wahan Pepsodent Germicheck ki lagataar 12 ghantey cavity wale germs per dishoom dishoom zaroori hai&#34;, the pack visual claim in the advertisement &#34;12 hour protection&#34;, was inadequately substantiated. &#34;The advertisement is misleading by implication and omission of other measures required to be taken for protection from caries after eating sugary food,&#39;&#39; ASCI observed.\r\nIn the case of Godrej Consumer Products Ltd it was noted that in the Cinthol ad &#34;Buy 3 Get 1 Free&#34;, is prominently displayed on the front of pack. However, this declaration is misleading by ambiguity and omission as the fourth pack is not of the same size. &#34;While the said claim was qualified by a disclaimer to declare the details of the free offer - &#34;Buy 3 units of 125g soaps and get 1 unit of 75g free&#34;, the placement position of the disclaimer was not on the same panel of the packaging as the claim made,&#39;&#39; ASCI has pointed out. It was concluded that the packaging claim, &#34;Buy 3 Get 1 Free&#34;, contravened Chapter I.4 of the ASCI guidelines.\r\nAmazon India was found to be on the wrong in connection with its Woodland Wallet for Men ad. The ad watchdog has taken the view that the disclaimer, &#34;Terms found to have contravened ASCI rules.','2017-07-06 03:41:59','draft','Top brands Amazon, Foodpanda, Vodafone, HUL under fire for wrong ads'),(36,'Deepika Padukone&#39;s Vanity Fair Cover. We Dare You To Look Away','admin','2017-07-06','173069.jpg','A very familiar, and lovely, face looks out of the cover of the August issue of&nbsp;Vanity Fair UK&#39;s jewellery edition. This is how the magazine describes actress Deepika Padukone: &#34;She&#39;s the star of India who&#39;s dazzling Hollywood; now she&#39;s got her eye on you.&#34; There&#39;s more about her awesomeness inside. &#34;Beloved in Bollywood and sought by Hollywood, Deepika Padukone set hearts aflutter when she graced the red-carpet at the Met Gala and Cannes 2017,&#34; begins the&nbsp;Vanity Fair&nbsp;piece on her. It ends: &#34;Infectiously warm and approachable, this is one Indian star the rest of the world needs to keep an eye on. Just allow yourself a moment to be distracted by the exquisite jewels she&#39;s wearing ... and then you can go back to gazing at the woman herself.&#34;We&#39;ll let you do exactly that - gaze on the woman herself, her sparkle almost (but not quite) equalled by the heavy-duty emerald and diamond earring dangling from her lobe. Deepika Padukone has been styled by Elizabeth Saltzman for the cover and the accompanying photoshoot.','2017-07-06 03:45:11','published','Deepika Padukone&#39;s Vanity Fair Cover');
/*!40000 ALTER TABLE `posts` ENABLE KEYS */;

--
-- Table structure for table `users`
--

DROP TABLE IF EXISTS `users`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8 */;
CREATE TABLE `users` (
  `id` int(4) NOT NULL AUTO_INCREMENT,
  `username` varchar(225) NOT NULL,
  `firstname` varchar(225) NOT NULL,
  `lastname` varchar(225) NOT NULL,
  `email` varchar(225) NOT NULL,
  `password` varchar(225) NOT NULL,
  `role` varchar(225) NOT NULL DEFAULT 'user',
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=MyISAM AUTO_INCREMENT=35 DEFAULT CHARSET=latin1;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `users`
--

/*!40000 ALTER TABLE `users` DISABLE KEYS */;
INSERT INTO `users` VALUES (17,'superadmin','admin','root','admin@gmail.com','$2y$10$lapZDjwd7TQxuUYpj1.QR.oDYVUHVpSrIrE3Du9uYVdfut8LbeeFy','superadmin'),(34,'rohit','rohit','mishra','asd@fma.com','$2y$10$3F9Ed09M.6XME1X4A8DjJeqUuKYaNgRl15Y2Hg6crzB.kyE63fSWi','admin'),(33,'admin','admin','admin','admin@admin.com','$2y$10$K2kbVo6EKfK3ohRczHeFTeQXp/QY1ntD6CYsE5HnnoXTRpHQxMmTS','admin'),(32,'Anita','Anita','Tripathi','Anita@news.com','$2y$10$7KfUKekvwokLRG0knATc0Oz5HDT1nU7atLW1pdJcoEiISAwfPukfK','user'),(31,'Subham','Subham','Arora','subham@news.com','$2y$10$kS5lgQuoeKg9tMmdp0dTxe9vrj7cULMleMUfZ50o4JvIz.ts3J8QC','admin'),(30,'Roshni','Roshni','Pathak','roshni@xolo.com','$2y$10$amwr587NQMax/y6oo52tceGocu8UeR3ZFSZTikVplS6n7cGZvxS6S','user'),(29,'Anirban','Anirban','Dutta','anirban@fmail.cm','$2y$10$1gC7/hXMInsGTViwqe4Rc.E04Wi8AZzd7HHVvLIMtcungTGZ.C1Me','user'),(28,'user','User','John','user@gmail.com','$2y$10$t.iuj8gRymllrHDcVvzcLOwPilfxwNKknJH2rnLr3zFdwRVzQnR7q','user');
/*!40000 ALTER TABLE `users` ENABLE KEYS */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-11-12 19:56:50
