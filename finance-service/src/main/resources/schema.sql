CREATE TABLE IF NOT EXISTS tuition_invoices (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    request_id VARCHAR(64) COLLATE utf8mb4_0900_bin NOT NULL,
    student_code VARCHAR(64) NOT NULL,
    student_name VARCHAR(255),
    course_code VARCHAR(64),
    credits INT,
    amount DECIMAL(12, 2) NOT NULL,
    source_mode ENUM('SYNC', 'ASYNC') NOT NULL,
    status ENUM('PROCESSED') NOT NULL,
    sent_at DATETIME(3) NOT NULL,
    received_at DATETIME(3) NOT NULL,
    processed_at DATETIME(3) NOT NULL,
    queue_wait_ms BIGINT NOT NULL,
    end_to_end_ms BIGINT NOT NULL,
    CONSTRAINT uq_tuition_invoices_request_id UNIQUE (request_id)
);

CREATE TABLE IF NOT EXISTS message_audit_logs (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    request_id VARCHAR(64) COLLATE utf8mb4_0900_bin,
    academic_attempt_id BIGINT,
    source_mode ENUM('SYNC', 'ASYNC') NOT NULL,
    event_type ENUM('PROCESSED', 'DUPLICATE_IGNORED', 'REJECTED_DLQ') NOT NULL,
    detail VARCHAR(500) NOT NULL,
    created_at DATETIME(3) NOT NULL
);

SET @upgrade_audit = IF(EXISTS(
    SELECT 1 FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'message_audit_logs' AND COLUMN_NAME = 'academic_attempt_id'
), 'DO 0', 'ALTER TABLE message_audit_logs ADD academic_attempt_id BIGINT');
PREPARE upgrade_audit FROM @upgrade_audit;
EXECUTE upgrade_audit;
DEALLOCATE PREPARE upgrade_audit;
