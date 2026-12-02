package demo.tuition.academic;

import demo.tuition.academic.TuitionRequest.Submission;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.List;

@Service
public class TuitionRequests {
    private final JdbcClient jdbc;

    public TuitionRequests(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public TuitionRequest start(String requestId, Submission submission, Mode mode, Instant sentAt) {
        var key = new GeneratedKeyHolder();
        jdbc.sql("""
                INSERT INTO tuition_requests
                    (request_id, student_code, student_name, course_code, credits, amount, mode, sent_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """)
                .params(requestId, submission.studentCode(), submission.studentName(), submission.courseCode(),
                        submission.credits(), submission.amount(), mode.name(), LocalDateTime.ofInstant(sentAt, ZoneOffset.UTC))
                .update(key, "id");
        return new TuitionRequest(requestId, submission.studentCode(), submission.studentName(), submission.courseCode(),
                submission.credits(), submission.amount(), sentAt, key.getKey().longValue());
    }

    public Attempt finish(TuitionRequest request, Mode mode, AcademicStatus status, int httpStatus,
                          Instant responseAt, String errorMessage) {
        long responseMs = Duration.between(request.sentAt(), responseAt).toMillis();
        String detail = errorMessage == null ? null : errorMessage.substring(0, Math.min(errorMessage.length(), 500));
        jdbc.sql("""
                UPDATE tuition_requests SET academic_status = ?, http_status = ?, response_at = ?,
                    academic_response_ms = ?, error_message = ? WHERE id = ?
                """)
                .params(status.name(), httpStatus, LocalDateTime.ofInstant(responseAt, ZoneOffset.UTC),
                        responseMs, detail, request.academicAttemptId())
                .update();
        return new Attempt(request.academicAttemptId(), request.requestId(), request.studentCode(), request.studentName(),
                request.courseCode(), request.credits(), request.amount(), mode, status, httpStatus, request.sentAt(),
                responseAt, responseMs, detail);
    }

    public List<Attempt> list() {
        return jdbc.sql("""
                SELECT id, request_id, student_code, student_name, course_code, credits, amount,
                    mode, academic_status, http_status, sent_at, response_at, academic_response_ms, error_message
                FROM tuition_requests ORDER BY id DESC
                """)
                .query((row, rowNumber) -> {
                    String status = row.getString("academic_status");
                    LocalDateTime response = row.getObject("response_at", LocalDateTime.class);
                    return new Attempt(row.getLong("id"), row.getString("request_id"), row.getString("student_code"),
                            row.getString("student_name"), row.getString("course_code"), row.getObject("credits", Integer.class),
                            row.getBigDecimal("amount"), Mode.valueOf(row.getString("mode")),
                            status == null ? null : AcademicStatus.valueOf(status), row.getObject("http_status", Integer.class),
                            row.getObject("sent_at", LocalDateTime.class).toInstant(ZoneOffset.UTC),
                            response == null ? null : response.toInstant(ZoneOffset.UTC),
                            row.getObject("academic_response_ms", Long.class), row.getString("error_message"));
                })
                .list();
    }

    public void reset() {
        jdbc.sql("DELETE FROM tuition_requests").update();
    }

    public enum Mode { SYNC, ASYNC }

    public enum AcademicStatus { COMPLETED, QUEUED, FAILED }

    public record Attempt(long id, String requestId, String studentCode, String studentName, String courseCode,
                          Integer credits, BigDecimal amount, Mode mode, AcademicStatus academicStatus,
                          Integer httpStatus, Instant sentAt, Instant responseAt, Long academicResponseMs,
                          String errorMessage) {}
}
