CREATE TABLE IF NOT EXISTS tuition_requests (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    request_id VARCHAR(64) COLLATE utf8mb4_0900_bin NOT NULL,
    student_code VARCHAR(64) NOT NULL,
    student_name VARCHAR(255),
    course_code VARCHAR(64),
    credits INT,
    amount DECIMAL(12, 2) NOT NULL,
    mode ENUM('SYNC', 'ASYNC') NOT NULL,
    academic_status ENUM('COMPLETED', 'QUEUED', 'FAILED'),
    http_status INT,
    sent_at DATETIME(3) NOT NULL,
    response_at DATETIME(3),
    academic_response_ms BIGINT,
    error_message VARCHAR(500),
    INDEX ix_tuition_requests_request_id (request_id)
);

SET @upgrade_requests = IF(EXISTS(
    SELECT 1 FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tuition_requests' AND COLUMN_NAME = 'student_id'
), 'ALTER TABLE tuition_requests
        MODIFY request_id VARCHAR(64) COLLATE utf8mb4_0900_bin NOT NULL,
        CHANGE student_id student_code VARCHAR(64) NOT NULL,
        ADD student_name VARCHAR(255), ADD course_code VARCHAR(64), ADD credits INT,
        MODIFY mode ENUM(''SYNC'', ''ASYNC'') NOT NULL,
        CHANGE status academic_status VARCHAR(10),
        ADD http_status INT, ADD response_at DATETIME(3),
        ADD academic_response_ms BIGINT, ADD error_message VARCHAR(500)', 'DO 0');
PREPARE upgrade_requests FROM @upgrade_requests;
EXECUTE upgrade_requests;
DEALLOCATE PREPARE upgrade_requests;

UPDATE tuition_requests SET academic_status = 'COMPLETED' WHERE academic_status = 'PROCESSED';
UPDATE tuition_requests SET academic_status = 'FAILED' WHERE academic_status = 'SENDING';

SET @upgrade_status = IF(EXISTS(
    SELECT 1 FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tuition_requests'
      AND COLUMN_NAME = 'academic_status' AND DATA_TYPE = 'varchar'
), 'ALTER TABLE tuition_requests MODIFY academic_status ENUM(''COMPLETED'', ''QUEUED'', ''FAILED'')', 'DO 0');
PREPARE upgrade_status FROM @upgrade_status;
EXECUTE upgrade_status;
DEALLOCATE PREPARE upgrade_status;
