package demo.tuition.finance;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;

@Entity
@Table(name = "tuition_invoices")
public class TuitionInvoice {
    public enum SourceMode { SYNC, ASYNC }

    public enum Status { PROCESSED }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 64)
    private String requestId;

    @Column(nullable = false, length = 64)
    private String studentCode;

    private String studentName;

    @Column(length = 64)
    private String courseCode;

    private Integer credits;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal amount;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private SourceMode sourceMode;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private Status status;

    @Column(nullable = false, columnDefinition = "DATETIME(3)")
    private Instant sentAt;

    @Column(nullable = false, columnDefinition = "DATETIME(3)")
    private Instant receivedAt;

    @Column(nullable = false, columnDefinition = "DATETIME(3)")
    private Instant processedAt;

    @Column(nullable = false)
    private long queueWaitMs;

    @Column(nullable = false)
    private long endToEndMs;

    protected TuitionInvoice() {
    }

    TuitionInvoice(TuitionRequest request, SourceMode sourceMode,
                   Instant sentAt, Instant receivedAt, Instant processedAt) {
        this.requestId = request.requestId();
        this.studentCode = request.studentCode();
        this.studentName = request.studentName();
        this.courseCode = request.courseCode();
        this.credits = request.credits();
        this.amount = request.amount().setScale(2);
        this.sourceMode = sourceMode;
        this.status = Status.PROCESSED;
        this.sentAt = sentAt;
        this.receivedAt = receivedAt;
        this.processedAt = processedAt;
        this.queueWaitMs = Duration.between(sentAt, receivedAt).toMillis();
        this.endToEndMs = Duration.between(sentAt, processedAt).toMillis();
    }

    public Long getId() {
        return id;
    }

    public String getRequestId() {
        return requestId;
    }

    public String getStudentCode() {
        return studentCode;
    }

    public String getStudentName() {
        return studentName;
    }

    public String getCourseCode() {
        return courseCode;
    }

    public Integer getCredits() {
        return credits;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public SourceMode getSourceMode() {
        return sourceMode;
    }

    public Status getStatus() {
        return status;
    }

    public Instant getSentAt() {
        return sentAt;
    }

    public Instant getReceivedAt() {
        return receivedAt;
    }

    public Instant getProcessedAt() {
        return processedAt;
    }

    public long getQueueWaitMs() {
        return queueWaitMs;
    }

    public long getEndToEndMs() {
        return endToEndMs;
    }
}
