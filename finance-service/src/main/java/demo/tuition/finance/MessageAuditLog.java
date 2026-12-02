package demo.tuition.finance;

import demo.tuition.finance.TuitionInvoice.SourceMode;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.time.Instant;
import java.time.temporal.ChronoUnit;

@Entity
@Table(name = "message_audit_logs")
public class MessageAuditLog {
    public enum EventType { PROCESSED, DUPLICATE_IGNORED, REJECTED_DLQ }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(length = 64)
    private String requestId;

    private Long academicAttemptId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private SourceMode sourceMode;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private EventType eventType;

    @Column(nullable = false, length = 500)
    private String detail;

    @Column(nullable = false, columnDefinition = "DATETIME(3)")
    private Instant createdAt;

    protected MessageAuditLog() {
    }

    MessageAuditLog(String requestId, Long academicAttemptId, SourceMode sourceMode, EventType eventType, String detail) {
        this.requestId = limit(requestId, 64);
        this.academicAttemptId = academicAttemptId;
        this.sourceMode = sourceMode;
        this.eventType = eventType;
        this.detail = limit(detail, 500);
        this.createdAt = Instant.now().truncatedTo(ChronoUnit.MILLIS);
    }

    private static String limit(String text, int maxLength) {
        if (text == null || text.length() <= maxLength) {
            return text;
        }
        return text.substring(0, maxLength);
    }

    public Long getId() {
        return id;
    }

    public String getRequestId() {
        return requestId;
    }

    public Long getAcademicAttemptId() {
        return academicAttemptId;
    }

    public SourceMode getSourceMode() {
        return sourceMode;
    }

    public EventType getEventType() {
        return eventType;
    }

    public String getDetail() {
        return detail;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
