package demo.tuition.academic;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@Service
public class TuitionProducer {
    private final RabbitTemplate rabbit;
    private final ObjectMapper json;

    public TuitionProducer(RabbitTemplate rabbit, ObjectMapper json) {
        this.rabbit = rabbit;
        this.json = json;
    }

    public void publish(TuitionRequest request) {
        var correlation = new CorrelationData(UUID.randomUUID().toString());
        try {
            // Persistent messages in a durable queue can survive a broker restart.
            Message message = MessageBuilder.withBody(json.writeValueAsBytes(request))
                    .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                    .setMessageId(request.requestId())
                    .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                    .build();
            rabbit.send("tuition.exchange", "tuition.create", message, correlation);

            var confirm = correlation.getFuture().get(3, TimeUnit.SECONDS);
            if (!confirm.isAck() || correlation.getReturned() != null) {
                throw new AmqpException("RabbitMQ did not accept and route the message");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new AmqpException("Interrupted while waiting for RabbitMQ", ex);
        } catch (JsonProcessingException | ExecutionException | TimeoutException ex) {
            throw new AmqpException("Could not publish the tuition request", ex);
        }
    }
}
