package demo.tuition.finance;

import com.rabbitmq.client.Channel;
import jakarta.validation.ConstraintViolationException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConversionException;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.time.Instant;

@Component
public class TuitionConsumer {
    private final Jackson2JsonMessageConverter json;
    private final TuitionService tuition;

    public TuitionConsumer(Jackson2JsonMessageConverter json, TuitionService tuition) {
        this.json = json;
        this.tuition = tuition;
    }

    @RabbitListener(queues = "tuition.queue")
    public void consume(Message message, Channel channel) throws IOException {
        Instant receivedAt = Instant.now();
        var properties = message.getMessageProperties();
        long deliveryTag = properties.getDeliveryTag();
        String requestId = properties.getMessageId();
        Long attemptId = null;
        try {
            properties.setInferredArgumentType(TuitionRequest.class);
            if (!(json.fromMessage(message) instanceof TuitionRequest request)) {
                throw new MessageConversionException("Expected a JSON tuition request");
            }
            if (request.requestId() != null) {
                requestId = request.requestId();
            }
            attemptId = request.academicAttemptId();
            tuition.processAsync(request, receivedAt);
        } catch (MessageConversionException | ConstraintViolationException ex) {
            tuition.rejectAsync(requestId, attemptId, ex.getMessage());
            channel.basicNack(deliveryTag, false, false);
            return;
        }

        // ACK after the invoice and audit transaction commits.
        channel.basicAck(deliveryTag, false);
    }
}
