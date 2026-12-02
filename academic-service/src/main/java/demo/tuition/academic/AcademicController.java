package demo.tuition.academic;

import com.fasterxml.jackson.annotation.JsonUnwrapped;
import demo.tuition.academic.FinanceClient.AuditLog;
import demo.tuition.academic.FinanceClient.DelayConfig;
import demo.tuition.academic.FinanceClient.Invoice;
import demo.tuition.academic.TuitionRequest.Submission;
import demo.tuition.academic.TuitionRequests.AcademicStatus;
import demo.tuition.academic.TuitionRequests.Attempt;
import demo.tuition.academic.TuitionRequests.Mode;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import org.springframework.amqp.AmqpException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/academic")
public class AcademicController {
    private static final List<String> DEMO_NAMES = List.of(
            "Nguyễn Minh An", "Trần Gia Linh", "Lê Hoàng Nam", "Phạm Thảo Vy", "Vũ Quang Huy");

    private final TuitionRequests requests;
    private final TuitionProducer producer;
    private final FinanceClient finance;

    public AcademicController(TuitionRequests requests, TuitionProducer producer, FinanceClient finance) {
        this.requests = requests;
        this.producer = producer;
        this.finance = finance;
    }

    @PostMapping("/tuitions/sync")
    public ResponseEntity<Attempt> sync(@Valid @RequestBody Submission submission) {
        Attempt attempt = send(submission, Mode.SYNC);
        return ResponseEntity.status(attempt.httpStatus()).body(attempt);
    }

    @PostMapping("/tuitions/async")
    public ResponseEntity<Attempt> async(@Valid @RequestBody Submission submission) {
        Attempt attempt = send(submission, Mode.ASYNC);
        return ResponseEntity.status(attempt.httpStatus()).body(attempt);
    }

    @GetMapping("/requests")
    public List<Attempt> listRequests() {
        return requests.list();
    }

    @GetMapping("/overview")
    public Overview overview() {
        List<Attempt> attempts = requests.list();
        try {
            List<AuditLog> auditLogs = finance.auditLogs();
            List<Invoice> invoices = finance.invoices();
            return new Overview(true, finance.config().processingDelayMs(), merge(attempts, invoices, auditLogs), auditLogs);
        } catch (RestClientException ex) {
            return new Overview(false, null, merge(attempts, List.of(), List.of()), List.of());
        }
    }

    @PostMapping("/demo/batch")
    public List<Attempt> batch(@Valid @RequestBody BatchRequest batch) {
        List<Attempt> results = new ArrayList<>();
        for (int i = 0; i < batch.count(); i++) {
            int student = i % DEMO_NAMES.size();
            int credits = 2 + student % 3;
            var submission = new Submission(null, "SV%03d".formatted(student + 1), DEMO_NAMES.get(student),
                    "INT" + (101 + student), credits, BigDecimal.valueOf(credits * 500_000L));
            results.add(send(submission, batch.mode()));
        }
        return results;
    }

    @PostMapping("/finance/config")
    public DelayConfig setFinanceDelay(@Valid @RequestBody DelayConfig config) {
        try {
            return finance.updateDelay(config);
        } catch (RestClientException ex) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Finance is unavailable", ex);
        }
    }

    @DeleteMapping("/reset")
    public ResetResult reset() {
        requests.reset();
        try {
            finance.reset();
            return new ResetResult(true);
        } catch (RestClientException ex) {
            return new ResetResult(false);
        }
    }

    private Attempt send(Submission submission, Mode mode) {
        String requestId = submission.requestId();
        if (requestId == null || requestId.isBlank()) {
            requestId = UUID.randomUUID().toString();
        }
        var request = requests.start(requestId, submission, mode, now());

        AcademicStatus status;
        int httpStatus;
        String errorMessage = null;
        try {
            if (mode == Mode.SYNC) {
                httpStatus = finance.submit(request);
                status = AcademicStatus.COMPLETED;
            } else {
                producer.publish(request);
                httpStatus = HttpStatus.ACCEPTED.value();
                status = AcademicStatus.QUEUED;
            }
        } catch (RestClientResponseException ex) {
            httpStatus = ex.getStatusCode().value();
            status = AcademicStatus.FAILED;
            errorMessage = "Finance returned HTTP " + httpStatus + ". " + ex.getResponseBodyAsString();
        } catch (RestClientException | AmqpException ex) {
            httpStatus = HttpStatus.SERVICE_UNAVAILABLE.value();
            status = AcademicStatus.FAILED;
            errorMessage = mode == Mode.SYNC ? "Finance did not respond: " + ex.getMessage()
                    : "RabbitMQ did not confirm delivery: " + ex.getMessage();
        }
        return requests.finish(request, mode, status, httpStatus, now(), errorMessage);
    }

    private List<OverviewRow> merge(List<Attempt> attempts, List<Invoice> invoices, List<AuditLog> auditLogs) {
        Map<String, Invoice> invoicesByRequest = new HashMap<>();
        for (Invoice invoice : invoices) {
            invoicesByRequest.put(invoice.requestId(), invoice);
        }

        Map<Long, AuditLog> firstAuditByAttempt = new HashMap<>();
        for (AuditLog log : auditLogs) {
            if (log.academicAttemptId() != null) {
                firstAuditByAttempt.put(log.academicAttemptId(), log);
            }
        }

        return attempts.stream().map(attempt -> {
            AuditLog audit = firstAuditByAttempt.get(attempt.id());
            String status = audit != null ? audit.eventType() : financeStatusFromResponse(attempt);
            Invoice invoice = invoicesByRequest.get(attempt.requestId());
            if (!"PROCESSED".equals(status) || invoice == null || !attempt.sentAt().equals(invoice.sentAt())) {
                return new OverviewRow(attempt, status, null, null, null, null);
            }
            return new OverviewRow(attempt, status, invoice.receivedAt(), invoice.processedAt(),
                    invoice.queueWaitMs(), invoice.endToEndMs());
        }).toList();
    }

    private String financeStatusFromResponse(Attempt attempt) {
        if (attempt.academicStatus() == AcademicStatus.COMPLETED) {
            return Integer.valueOf(200).equals(attempt.httpStatus()) ? "DUPLICATE_IGNORED" : "PROCESSED";
        }
        return attempt.academicStatus() == AcademicStatus.FAILED ? "FAILED" : "WAITING";
    }

    private static Instant now() {
        return Instant.now().truncatedTo(ChronoUnit.MILLIS);
    }

    public record BatchRequest(@NotNull Mode mode, @NotNull @Positive Integer count) {}

    public record ResetResult(boolean financeReset) {}

    public record Overview(boolean financeOnline, Integer processingDelayMs, List<OverviewRow> requests,
                           List<AuditLog> auditLogs) {}

    public record OverviewRow(@JsonUnwrapped Attempt attempt, String financeStatus, Instant receivedAt,
                              Instant processedAt, Long queueWaitMs, Long endToEndMs) {}
}
