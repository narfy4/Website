
-- =========================================================
-- FORMULA 1 DATABASE: CREATE TABLES AND IMPORT CSV DATA
-- MySQL 8.0+
-- =========================================================

SET GLOBAL local_infile = 1;
SHOW GLOBAL VARIABLES LIKE 'local_infile';

CREATE DATABASE IF NOT EXISTS Formula1;
USE Formula1;

SET FOREIGN_KEY_CHECKS = 1;

-- =========================================================
-- 1. CREATE TABLES
-- =========================================================

CREATE TABLE IF NOT EXISTS Status (
    statusId INT PRIMARY KEY,
    status VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS Constructors (
    constructorId INT PRIMARY KEY,
    constructorRef VARCHAR(100),
    name VARCHAR(100),
    nationality VARCHAR(100),
    url VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS Drivers (
    driverId INT PRIMARY KEY,
    driverRef VARCHAR(100),
    number INT,
    code VARCHAR(10),
    forename VARCHAR(100),
    surname VARCHAR(100),
    dob DATE,
    nationality VARCHAR(100),
    url VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS Circuits (
    circuitId INT PRIMARY KEY,
    circuitRef VARCHAR(100),
    name VARCHAR(150),
    location VARCHAR(100),
    country VARCHAR(100),
    lat DECIMAL(10,7),
    lng DECIMAL(10,7),
    alt INT,
    url VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS Seasons (
    `year` INT PRIMARY KEY,
    url VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS Races (
    raceId INT PRIMARY KEY,
    `year` INT,
    round INT,
    circuitId INT,
    name VARCHAR(150),
    date DATE,
    time TIME,
    url VARCHAR(255),
    fp1_date DATE,
    fp1_time TIME,
    fp2_date DATE,
    fp2_time TIME,
    fp3_date DATE,
    fp3_time TIME,
    quali_date DATE,
    quali_time TIME,
    sprint_date DATE,
    sprint_time TIME,
    FOREIGN KEY (`year`) REFERENCES Seasons(`year`),
    FOREIGN KEY (circuitId) REFERENCES Circuits(circuitId)
);

CREATE TABLE IF NOT EXISTS PitStops (
    raceId INT,
    driverId INT,
    stop INT,
    lap INT,
    time VARCHAR(20),
    duration VARCHAR(20),
    milliseconds BIGINT,
    PRIMARY KEY (raceId, driverId, stop),
    FOREIGN KEY (raceId) REFERENCES Races(raceId),
    FOREIGN KEY (driverId) REFERENCES Drivers(driverId)
);

CREATE TABLE IF NOT EXISTS LapTimes (
    raceId INT,
    driverId INT,
    lap INT,
    position INT,
    time VARCHAR(20),
    milliseconds INT,
    PRIMARY KEY (raceId, driverId, lap),
    FOREIGN KEY (raceId) REFERENCES Races(raceId),
    FOREIGN KEY (driverId) REFERENCES Drivers(driverId)
);

CREATE TABLE IF NOT EXISTS DriverStandings (
    raceId INT,
    driverId INT,
    points DECIMAL(8,2),
    position INT,
    positionText VARCHAR(10),
    wins INT,
    PRIMARY KEY (raceId, driverId),
    FOREIGN KEY (raceId) REFERENCES Races(raceId),
    FOREIGN KEY (driverId) REFERENCES Drivers(driverId)
);

CREATE TABLE IF NOT EXISTS ConstructorStandings (
    raceId INT,
    constructorId INT,
    points DECIMAL(8,2),
    position INT,
    positionText VARCHAR(10),
    wins INT,
    PRIMARY KEY (raceId, constructorId),
    FOREIGN KEY (raceId) REFERENCES Races(raceId),
    FOREIGN KEY (constructorId) REFERENCES Constructors(constructorId)
);

CREATE TABLE IF NOT EXISTS ConstructorResults (
    raceId INT,
    constructorId INT,
    points DECIMAL(8,2),
    status VARCHAR(50),
    PRIMARY KEY (raceId, constructorId),
    FOREIGN KEY (raceId) REFERENCES Races(raceId),
    FOREIGN KEY (constructorId) REFERENCES Constructors(constructorId)
);

CREATE TABLE IF NOT EXISTS Qualifying (
    raceId INT,
    driverId INT,
    constructorId INT,
    number INT,
    position INT,
    q1 VARCHAR(20),
    q2 VARCHAR(20),
    q3 VARCHAR(20),
    PRIMARY KEY (raceId, driverId),
    FOREIGN KEY (raceId) REFERENCES Races(raceId),
    FOREIGN KEY (driverId) REFERENCES Drivers(driverId),
    FOREIGN KEY (constructorId) REFERENCES Constructors(constructorId)
);

CREATE TABLE IF NOT EXISTS SprintResults (
    raceId INT,
    driverId INT,
    constructorId INT,
    number INT,
    grid INT,
    position INT,
    positionText VARCHAR(10),
    positionOrder INT,
    points DECIMAL(8,2),
    laps INT,
    time VARCHAR(20),
    milliseconds INT,
    fastestLap INT,
    fastestLapTime VARCHAR(20),
    fastestLapSpeed DECIMAL(10,3),
    statusId INT,
    PRIMARY KEY (raceId, driverId),
    FOREIGN KEY (raceId) REFERENCES Races(raceId),
    FOREIGN KEY (driverId) REFERENCES Drivers(driverId),
    FOREIGN KEY (constructorId) REFERENCES Constructors(constructorId),
    FOREIGN KEY (statusId) REFERENCES Status(statusId)
);

CREATE TABLE IF NOT EXISTS Results (
    resultId INT PRIMARY KEY,
    raceId INT,
    driverId INT,
    constructorId INT,
    number INT,
    grid INT,
    position INT,
    positionText VARCHAR(10),
    positionOrder INT,
    points DECIMAL(8,2),
    laps INT,
    time VARCHAR(20),
    milliseconds INT,
    fastestLap INT,
    `rank` INT,
    fastestLapTime VARCHAR(20),
    fastestLapSpeed DECIMAL(10,3),
    statusId INT,
    FOREIGN KEY (raceId) REFERENCES Races(raceId),
    FOREIGN KEY (driverId) REFERENCES Drivers(driverId),
    FOREIGN KEY (constructorId) REFERENCES Constructors(constructorId),
    FOREIGN KEY (statusId) REFERENCES Status(statusId)
);

-- =========================================================
-- 2. IMPORT CSV DATA
-- Parent tables first, followed by dependent tables.
-- =========================================================

-- STATUS

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/status.csv'
INTO TABLE Status
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(statusId, status);

-- CONSTRUCTORS

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/constructors.csv'
INTO TABLE Constructors
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(constructorId, constructorRef, name, nationality, url);

-- DRIVERS

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/drivers.csv'
INTO TABLE Drivers
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(driverId, driverRef, @number, code, forename, surname,
 @dob, nationality, url)
SET
number = NULLIF(@number, ''),
dob = NULLIF(@dob, '');

-- CIRCUITS

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/circuits.csv'
INTO TABLE Circuits
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(circuitId, circuitRef, name, location, country,
 @lat, @lng, @alt, url)
SET
lat = NULLIF(@lat, ''),
lng = NULLIF(@lng, ''),
alt = NULLIF(@alt, '');

-- SEASONS

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/seasons.csv'
INTO TABLE Seasons
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(`year`, url);

-- RACES

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/races.csv'
INTO TABLE Races
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(raceId, `year`, round, circuitId, name,
 @date, @time, url,
 @fp1_date, @fp1_time,
 @fp2_date, @fp2_time,
 @fp3_date, @fp3_time,
 @quali_date, @quali_time,
 @sprint_date, @sprint_time)
SET
date = NULLIF(@date, ''),
time = NULLIF(@time, ''),
fp1_date = NULLIF(@fp1_date, ''),
fp1_time = NULLIF(@fp1_time, ''),
fp2_date = NULLIF(@fp2_date, ''),
fp2_time = NULLIF(@fp2_time, ''),
fp3_date = NULLIF(@fp3_date, ''),
fp3_time = NULLIF(@fp3_time, ''),
quali_date = NULLIF(@quali_date, ''),
quali_time = NULLIF(@quali_time, ''),
sprint_date = NULLIF(@sprint_date, ''),
sprint_time = NULLIF(@sprint_time, '');

-- PIT STOPS
-- No extra ID column in this CSV.

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/pit_stops.csv'
INTO TABLE PitStops
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(raceId, driverId, stop, lap, time, duration, milliseconds);

-- LAP TIMES
-- No extra ID column in this CSV.

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/lap_times.csv'
INTO TABLE LapTimes
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(raceId, driverId, lap, position, time, milliseconds);

-- DRIVER STANDINGS
-- Discard driverStandingsId.

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/driver_standings.csv'
INTO TABLE DriverStandings
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(@discardedId, raceId, driverId, points,
 position, positionText, wins);

-- CONSTRUCTOR STANDINGS
-- Discard constructorStandingsId.

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/constructor_standings.csv'
INTO TABLE ConstructorStandings
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(@discardedId, raceId, constructorId, points,
 position, positionText, wins);

-- CONSTRUCTOR RESULTS
-- Discard constructorResultsId.

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/constructor_results.csv'
INTO TABLE ConstructorResults
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(@discardedId, raceId, constructorId, points, status);

-- QUALIFYING
-- Discard qualifyId.

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/qualifying.csv'
INTO TABLE Qualifying
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(@discardedId, raceId, driverId, constructorId,
 number, position, q1, q2, q3);

-- SPRINT RESULTS
-- Discard resultId.

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/sprint_results.csv'
INTO TABLE SprintResults
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(@discardedId, raceId, driverId, constructorId,
 number, grid, position, positionText, positionOrder,
 points, laps, time, milliseconds, fastestLap,
 fastestLapTime, fastestLapSpeed, statusId);

-- RESULTS
-- Keep resultId because it is the primary key.

LOAD DATA LOCAL INFILE
'E:/School/FA26/CS3743/Project/CS3743/CSV/results.csv'
INTO TABLE Results
FIELDS TERMINATED BY ','
ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(resultId, raceId, driverId, constructorId, number, grid,
 @position, positionText, positionOrder, points, laps, time,
 milliseconds, fastestLap, `rank`, fastestLapTime,
 fastestLapSpeed, statusId)
SET
position = NULLIF(@position, '');

-- =========================================================
-- 3. VERIFY IMPORT
-- =========================================================

SELECT 'Status' AS table_name, COUNT(*) AS row_count FROM Status
UNION ALL SELECT 'Constructors', COUNT(*) FROM Constructors
UNION ALL SELECT 'Drivers', COUNT(*) FROM Drivers
UNION ALL SELECT 'Circuits', COUNT(*) FROM Circuits
UNION ALL SELECT 'Seasons', COUNT(*) FROM Seasons
UNION ALL SELECT 'Races', COUNT(*) FROM Races
UNION ALL SELECT 'PitStops', COUNT(*) FROM PitStops
UNION ALL SELECT 'LapTimes', COUNT(*) FROM LapTimes
UNION ALL SELECT 'DriverStandings', COUNT(*) FROM DriverStandings
UNION ALL SELECT 'ConstructorStandings', COUNT(*) FROM ConstructorStandings
UNION ALL SELECT 'ConstructorResults', COUNT(*) FROM ConstructorResults
UNION ALL SELECT 'Qualifying', COUNT(*) FROM Qualifying
UNION ALL SELECT 'SprintResults', COUNT(*) FROM SprintResults
UNION ALL SELECT 'Results', COUNT(*) FROM Results;
