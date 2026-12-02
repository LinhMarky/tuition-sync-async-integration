package demo.tuition.finance;

import demo.tuition.finance.MessageAuditLog.EventType;
import demo.tuition.finance.TuitionInvoice.SourceMode;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

@Service
public class TuitionService {
    private static final Instant DATETIME_MIN = Instant.parse("1000-01-01T00:00:00Z");
    private static final Instant DATETIME_MAX = Instant.parse("9999-12-31T23:59:59.499Z");

    private final TuitionInvoiceRepository invoices;
    private final MessageAuditLogRepository auditLogs;
    private final Validator validator;
    private final TransactionTemplate transactions;
    private final AtomicInteger processingDelayMs = new AtomicInteger(0);

    public TuitionService(TuitionInvoiceRepository invoices, MessageAuditLogRepository auditLogs,
                          Validator validator, PlatformTransactionManager transactionManager) {
        this.invoices = invoices;
        this.auditLogs = auditLogs;
        this.validator = validator;
        this.transactions = new TransactionTemplate(transactionManager);
    }

    public ProcessResult processSync(TuitionRequest request, Instant receivedAt) {
        return process(request, receivedAt, SourceMode.SYNC);
    }

    public ProcessResult processAsync(TuitionRequest request, Instant receivedAt) {
        return process(request, receivedAt, SourceMode.ASYNC);
    }

    private ProcessResult process(TuitionRequest request, Instant receivedAt, SourceMode sourceMode) {
        var violations = validator.validate(request);
        if (!violations.isEmpty()) {
            throw new ConstraintViolationException(violations);
        }
        Instant received = receivedAt.truncatedTo(ChronoUnit.MILLIS);
        Instant sent = request.sentAt() == null ? received : request.sentAt().truncatedTo(ChronoUnit.MILLIS);
        if (sent.isBefore(DATETIME_MIN) || sent.isAfter(DATETIME_MAX)) {
            throw new ConstraintViolationException("sentAt is outside the supported DATETIME range", Set.of());
        }

        waitForProcessingDelay();
        String requestId = request.requestId();
        Long attemptId = request.academicAttemptId();
        try {
            return transactions.execute(transaction -> {
                if (invoices.existsByRequestId(requestId)) {
                    return duplicate(invoices.findByRequestId(requestId).orElseThrow(), attemptId, sourceMode);
                }
                Instant processedAt = Instant.now().truncatedTo(ChronoUnit.MILLIS);
                var invoice = invoices.saveAndFlush(new TuitionInvoice(request, sourceMode, sent, received, processedAt));
                auditLogs.save(new MessageAuditLog(requestId, attemptId, sourceMode, EventType.PROCESSED, "Invoice created"));
                return new ProcessResult(EventType.PROCESSED, invoice);
            });
        } catch (DataIntegrityViolationException ex) {
            // UNIQUE request_id picks the winner. Read that invoice after the failed insert rolls back.
            return transactions.execute(transaction ->
                    duplicate(invoices.findByRequestId(requestId).orElseThrow(() -> ex), attemptId, sourceMode));
        }
    }

    private ProcessResult duplicate(TuitionInvoice invoice, Long attemptId, SourceMode sourceMode) {
        auditLogs.save(new MessageAuditLog(invoice.getRequestId(), attemptId, sourceMode,
                EventType.DUPLICATE_IGNORED, "Invoice already exists"));
        return new ProcessResult(EventType.DUPLICATE_IGNORED, invoice);
    }

    @Transactional
    public void rejectAsync(String requestId, Long attemptId, String detail) {
        auditLogs.save(new MessageAuditLog(requestId, attemptId, SourceMode.ASYNC, EventType.REJECTED_DLQ, detail));
    }

    private void waitForProcessingDelay() {
        int delay = processingDelayMs.get();
        if (delay > 0) {
            try {
                Thread.sleep(delay);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Tuition processing interrupted", ex);
            }
        }
    }

    public int getProcessingDelayMs() {
        return processingDelayMs.get();
    }

    public void setProcessingDelayMs(int delay) {
        processingDelayMs.set(delay);
    }

    public List<TuitionInvoice> listInvoices() {
        return invoices.findAllByOrderByIdDesc();
    }

    public List<MessageAuditLog> listAuditLogs() {
        return auditLogs.findAllByOrderByIdDesc();
    }

    @Transactional
    public void reset() {
        invoices.deleteAllInBatch();
        auditLogs.deleteAllInBatch();
    }

    public record ProcessResult(EventType status, TuitionInvoice invoice) {}
}
