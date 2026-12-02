package demo.tuition.academic;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

import java.time.Instant;
import java.util.List;

@Component
public class FinanceClient {
    private final RestClient finance;

    public FinanceClient(RestClient.Builder builder, @Value("${finance.base-url}") String baseUrl) {
        var timeouts = new SimpleClientHttpRequestFactory();
        timeouts.setConnectTimeout(2000);
        timeouts.setReadTimeout(5000);
        finance = builder.baseUrl(baseUrl).requestFactory(timeouts).build();
    }

    public int submit(TuitionRequest request) {
        return finance.post().uri("/api/finance/tuitions")
                .contentType(MediaType.APPLICATION_JSON).body(request)
                .retrieve().toBodilessEntity().getStatusCode().value();
    }

    public List<Invoice> invoices() {
        return required(finance.get().uri("/api/finance/tuitions")
                .retrieve().body(new ParameterizedTypeReference<List<Invoice>>() {}));
    }

    public List<AuditLog> auditLogs() {
        return required(finance.get().uri("/api/finance/audit-logs")
                .retrieve().body(new ParameterizedTypeReference<List<AuditLog>>() {}));
    }

    public DelayConfig config() {
        return required(finance.get().uri("/api/finance/config").retrieve().body(DelayConfig.class));
    }

    public DelayConfig updateDelay(DelayConfig config) {
        return required(finance.post().uri("/api/finance/config")
                .contentType(MediaType.APPLICATION_JSON).body(config).retrieve().body(DelayConfig.class));
    }

    public void reset() {
        finance.delete().uri("/api/finance/reset").retrieve().toBodilessEntity();
    }

    private static <T> T required(T body) {
        if (body == null) {
            throw new RestClientException("Finance returned an empty response");
        }
        return body;
    }

    public record Invoice(String requestId, Instant sentAt, Instant receivedAt, Instant processedAt,
                          long queueWaitMs, long endToEndMs) {}

    public record AuditLog(long id, String requestId, Long academicAttemptId, String sourceMode, String eventType,
                           String detail, Instant createdAt) {}

    public record DelayConfig(@NotNull @PositiveOrZero Integer processingDelayMs) {}
}
