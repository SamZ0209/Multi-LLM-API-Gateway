-- MySQL dump 10.13  Distrib 26.7.0, for macos26.6 (arm64)
--
-- Host: localhost    Database: llm_gateway
-- ------------------------------------------------------
-- Server version	26.7.0

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;
SET @MYSQLDUMP_TEMP_LOG_BIN = @@SESSION.SQL_LOG_BIN;
SET @@SESSION.SQL_LOG_BIN= 0;

--
-- GTID state at the beginning of the backup 
--

SET @@GLOBAL.GTID_PURGED=/*!80000 '+'*/ 'e41d0ea8-c5ca-11f1-b909-686add16d5ec:1-131';

--
-- Current Database: `llm_gateway`
--

CREATE DATABASE /*!32312 IF NOT EXISTS*/ `llm_gateway` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;

USE `llm_gateway`;

--
-- Table structure for table `AI_Models`
--

DROP TABLE IF EXISTS `AI_Models`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `AI_Models` (
  `model_id` int NOT NULL AUTO_INCREMENT,
  `provider_name` varchar(50) NOT NULL,
  `model_name` varchar(100) NOT NULL,
  `cost_per_million_tokens` decimal(12,6) NOT NULL,
  PRIMARY KEY (`model_id`),
  UNIQUE KEY `provider_name` (`provider_name`,`model_name`),
  CONSTRAINT `ai_models_chk_1` CHECK ((`cost_per_million_tokens` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `AI_Models`
--

LOCK TABLES `AI_Models` WRITE;
/*!40000 ALTER TABLE `AI_Models` DISABLE KEYS */;
INSERT INTO `AI_Models` VALUES (1,'OpenAI','openai/gpt-4o-mini',0.500000),(3,'Anthropic','anthropic/claude-haiku-4-5',2.000000),(4,'Google','gemini/gemini-3.5-flash-lite',1.000000);
/*!40000 ALTER TABLE `AI_Models` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Temporary view structure for view `model_performance`
--

DROP TABLE IF EXISTS `model_performance`;
/*!50001 DROP VIEW IF EXISTS `model_performance`*/;
SET @saved_cs_client     = @@character_set_client;
/*!50503 SET character_set_client = utf8mb4 */;
/*!50001 CREATE VIEW `model_performance` AS SELECT 
 1 AS `model_id`,
 1 AS `provider_name`,
 1 AS `model_name`,
 1 AS `cost_per_million_tokens`,
 1 AS `attempts`,
 1 AS `success_rate`,
 1 AS `avg_latency_ms`,
 1 AS `avg_tokens`,
 1 AS `estimated_cost`*/;
SET character_set_client = @saved_cs_client;

--
-- Table structure for table `Performance_Metrics`
--

DROP TABLE IF EXISTS `Performance_Metrics`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Performance_Metrics` (
  `metric_id` int NOT NULL AUTO_INCREMENT,
  `request_id` int NOT NULL,
  `tokens_used` int NOT NULL,
  `latency_ms` int NOT NULL,
  `status_code` int NOT NULL,
  PRIMARY KEY (`metric_id`),
  UNIQUE KEY `request_id` (`request_id`),
  CONSTRAINT `performance_metrics_ibfk_1` FOREIGN KEY (`request_id`) REFERENCES `Requests` (`request_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `performance_metrics_chk_1` CHECK ((`tokens_used` >= 0)),
  CONSTRAINT `performance_metrics_chk_2` CHECK ((`latency_ms` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=31 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Performance_Metrics`
--

LOCK TABLES `Performance_Metrics` WRITE;
/*!40000 ALTER TABLE `Performance_Metrics` DISABLE KEYS */;
INSERT INTO `Performance_Metrics` VALUES (7,7,64,5465,200),(8,8,51,5404,200),(9,9,75,4126,200),(10,10,513,5284,200),(11,11,525,8215,200),(12,12,523,18585,200),(13,13,513,5386,200),(14,14,61,6189,200),(15,15,53,4330,200),(16,16,67,4053,200),(17,17,84,2956,200),(18,18,69,3346,200),(19,19,85,3899,200),(20,20,211,5244,200),(21,21,212,6863,200),(22,22,212,4127,200),(23,23,121,5132,200),(24,24,94,2751,200),(25,25,120,3963,200),(26,26,528,9694,200),(27,27,518,13399,200),(28,28,528,6922,200),(29,29,66,5014,200),(30,30,71,1555,200);
/*!40000 ALTER TABLE `Performance_Metrics` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `Requests`
--

DROP TABLE IF EXISTS `Requests`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `Requests` (
  `request_id` int NOT NULL AUTO_INCREMENT,
  `model_id` int NOT NULL,
  `time_stamp` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `prompt_word_count` int NOT NULL,
  PRIMARY KEY (`request_id`),
  KEY `model_id` (`model_id`),
  CONSTRAINT `requests_ibfk_1` FOREIGN KEY (`model_id`) REFERENCES `AI_Models` (`model_id`) ON UPDATE CASCADE,
  CONSTRAINT `requests_chk_1` CHECK ((`prompt_word_count` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=31 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `Requests`
--

LOCK TABLES `Requests` WRITE;
/*!40000 ALTER TABLE `Requests` DISABLE KEYS */;
INSERT INTO `Requests` VALUES (7,1,'2026-12-09 02:10:21',6),(8,4,'2026-12-09 02:20:09',6),(9,3,'2026-12-09 02:20:24',6),(10,4,'2026-12-09 02:41:31',3),(11,3,'2026-12-09 02:46:39',3),(12,1,'2026-12-09 02:47:35',3),(13,4,'2026-12-09 02:49:05',3),(14,1,'2026-12-09 07:03:19',6),(15,4,'2026-12-09 07:03:26',6),(16,3,'2026-12-09 07:03:31',6),(17,1,'2026-12-09 07:03:35',6),(18,4,'2026-12-09 07:03:39',6),(19,3,'2026-12-09 07:03:44',6),(20,1,'2026-12-09 07:03:50',7),(21,4,'2026-12-09 07:03:59',7),(22,3,'2026-12-09 07:04:03',7),(23,1,'2026-12-09 07:04:10',7),(24,4,'2026-12-09 07:04:13',7),(25,3,'2026-12-09 07:04:18',7),(26,1,'2026-12-09 07:04:29',8),(27,4,'2026-12-09 07:04:43',8),(28,3,'2026-12-09 07:04:51',8),(29,1,'2026-12-09 20:25:15',9),(30,3,'2026-12-09 20:25:48',9);
/*!40000 ALTER TABLE `Requests` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Current Database: `llm_gateway`
--

USE `llm_gateway`;

--
-- Final view structure for view `model_performance`
--

/*!50001 DROP VIEW IF EXISTS `model_performance`*/;
/*!50001 SET @saved_cs_client          = @@character_set_client */;
/*!50001 SET @saved_cs_results         = @@character_set_results */;
/*!50001 SET @saved_col_connection     = @@collation_connection */;
/*!50001 SET character_set_client      = utf8mb4 */;
/*!50001 SET character_set_results     = utf8mb4 */;
/*!50001 SET collation_connection      = utf8mb4_unicode_ci */;
/*!50001 CREATE ALGORITHM=UNDEFINED */
/*!50013 DEFINER=`root`@`localhost` SQL SECURITY DEFINER */
/*!50001 VIEW `model_performance` AS select `m`.`model_id` AS `model_id`,`m`.`provider_name` AS `provider_name`,`m`.`model_name` AS `model_name`,`m`.`cost_per_million_tokens` AS `cost_per_million_tokens`,count(`p`.`metric_id`) AS `attempts`,avg((case when (`p`.`status_code` between 200 and 299) then 1.0 when (`p`.`metric_id` is not null) then 0.0 end)) AS `success_rate`,avg((case when (`p`.`status_code` between 200 and 299) then `p`.`latency_ms` end)) AS `avg_latency_ms`,avg((case when (`p`.`status_code` between 200 and 299) then `p`.`tokens_used` end)) AS `avg_tokens`,sum(((`p`.`tokens_used` * `m`.`cost_per_million_tokens`) / 1000000)) AS `estimated_cost` from ((`ai_models` `m` left join `requests` `r` on((`m`.`model_id` = `r`.`model_id`))) left join `performance_metrics` `p` on((`r`.`request_id` = `p`.`request_id`))) group by `m`.`model_id`,`m`.`provider_name`,`m`.`model_name`,`m`.`cost_per_million_tokens` */;
/*!50001 SET character_set_client      = @saved_cs_client */;
/*!50001 SET character_set_results     = @saved_cs_results */;
/*!50001 SET collation_connection      = @saved_col_connection */;
SET @@SESSION.SQL_LOG_BIN = @MYSQLDUMP_TEMP_LOG_BIN;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-09 16:04:42
