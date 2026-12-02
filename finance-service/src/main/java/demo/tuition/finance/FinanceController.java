package demo.tuition.finance;

import demo.tuition.finance.MessageAuditLog.EventType;
import demo.tuition.finance.TuitionService.ProcessResult;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import java.time.Instant;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/finance")
public class FinanceController {
    private final TuitionService tuition;

    public FinanceController(TuitionService tuition) {
        this.tuition = tuition;
    }

    @PostMapping("/tuitions")
    public ResponseEntity<ProcessResult> create(@RequestBody TuitionRequest request) {
        ProcessResult result = tuition.processSync(request, Instant.now());
        HttpStatus status = result.status() == EventType.PROCESSED ? HttpStatus.CREATED : HttpStatus.OK;
        return ResponseEntity.status(status).body(result);
    }

    @GetMapping("/tuitions")
    public List<TuitionInvoice> listInvoices() {
        return tuition.listInvoices();
    }

    @GetMapping("/audit-logs")
    public List<MessageAuditLog> listAuditLogs() {
        return tuition.listAuditLogs();
    }

    @GetMapping("/config")
    public DelayConfig getConfig() {
        return new DelayConfig(tuition.getProcessingDelayMs());
    }

    @PostMapping("/config")
    public DelayConfig updateConfig(@Valid @RequestBody DelayConfig config) {
        tuition.setProcessingDelayMs(config.processingDelayMs());
        return config;
    }

    @DeleteMapping("/reset")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void reset() {
        tuition.reset();
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "UP");
    }

    @ExceptionHandler(ConstraintViolationException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public Map<String, String> invalidTuition(ConstraintViolationException ex) {
        return Map.of("detail", ex.getMessage());
    }

    public record DelayConfig(@NotNull @PositiveOrZero Integer processingDelayMs) {}
}
