package com.stackpractices.openapidocs;

import java.util.List;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class BookApiApplication {
    public static void main(String[] args) {
        SpringApplication.run(BookApiApplication.class, args);
    }

    @GetMapping("/books")
    public Page listBooks(@RequestParam(defaultValue = "1") int page, @RequestParam(defaultValue = "20") int limit) {
        return new Page(List.of(), page, limit, 0);
    }

    public record Book(String id, String title, String isbn, double price) {}
    public record Page(List<Book> data, int page, int limit, int total) {}
}
