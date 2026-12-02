package demo.tuition.finance;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.SimpleMessageConverter;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitConfig {
    @Bean
    Declarables tuitionTopology() {
        // Durable exchanges and queues survive a broker restart.
        var exchange = new DirectExchange("tuition.exchange", true, false);
        var deadLetterExchange = new DirectExchange("tuition.dlx", true, false);
        var deadLetterQueue = QueueBuilder.durable("tuition.dlq").build();

        // A rejected message is routed through tuition.dlx to tuition.dlq.
        var queue = QueueBuilder.durable("tuition.queue")
                .deadLetterExchange(deadLetterExchange.getName())
                .deadLetterRoutingKey(deadLetterQueue.getName())
                .build();

        return new Declarables(exchange, deadLetterExchange, deadLetterQueue, queue,
                BindingBuilder.bind(queue).to(exchange).with("tuition.create"),
                BindingBuilder.bind(deadLetterQueue).to(deadLetterExchange).with(deadLetterQueue.getName()));
    }

    @Bean
    Jackson2JsonMessageConverter tuitionJsonConverter(ObjectMapper json) {
        return new Jackson2JsonMessageConverter(json, TuitionRequest.class.getPackageName());
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer, ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        // Pass the raw delivery to the listener so it can audit invalid JSON before sending a NACK.
        factory.setMessageConverter(new SimpleMessageConverter() {
            @Override
            public Object fromMessage(Message message) {
                return message.getBody();
            }
        });
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(1);
        return factory;
    }
}
