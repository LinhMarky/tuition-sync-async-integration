package demo.tuition.finance;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface TuitionInvoiceRepository extends JpaRepository<TuitionInvoice, Long> {
    boolean existsByRequestId(String requestId);

    Optional<TuitionInvoice> findByRequestId(String requestId);

    List<TuitionInvoice> findAllByOrderByIdDesc();
}
