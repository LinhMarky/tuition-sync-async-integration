package demo.tuition.academic;

import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;
import java.time.Instant;

public record TuitionRequest(String requestId, String studentCode, String studentName, String courseCode,
                             Integer credits, BigDecimal amount, Instant sentAt, long academicAttemptId) {

    public record Submission(
            @Size(max = 64) String requestId,
            @NotBlank @Size(max = 64) String studentCode,
            @Size(max = 255) String studentName,
            @Size(max = 64) String courseCode,
            Integer credits,
            @NotNull @Digits(integer = 10, fraction = 2) BigDecimal amount) {}
}
