package demo.tuition.finance;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface MessageAuditLogRepository extends JpaRepository<MessageAuditLog, Long> {
    List<MessageAuditLog> findAllByOrderByIdDesc();
}
