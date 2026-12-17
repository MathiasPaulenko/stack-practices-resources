using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;

class Program
{
    static int Main(string[] args)
    {
        if (args.Length > 0 && args[0] == "probe")
        {
            RunProbe();
            return 0;
        }

        var customer = new Customer
        {
            Id = 1,
            Name = "Alice",
            Email = "alice@example.com"
        };

        Console.WriteLine($"Email valid: {customer.IsValidEmail()}");
        Console.WriteLine(customer.GetDisplayName());

        var order = new Order
        {
            Id = Guid.Parse("01933f5e-7a9c-7f2e-8f3a-2c1d0b9e8a7f"),
            CustomerEmail = customer.Email,
            Items = new List<OrderItem>
            {
                new OrderItem { Name = "Book", Price = 20m, Quantity = 2 }
            },
            Total = 40m,
            CreatedAt = new DateTime(2026, 1, 15, 10, 30, 0, DateTimeKind.Utc)
        };

        Console.WriteLine($"Order valid: {order.IsValid()}");

        order.ApplyDiscount(10);
        Console.WriteLine($"After 10% discount: {order.Total}");

        order.ApplyCoupon("SAVE10");
        Console.WriteLine($"After SAVE10 coupon: {order.Total}");

        var json = order.ToJson();
        Console.WriteLine($"JSON: {json}");

        var roundTrip = Order.FromJson(json);
        Console.WriteLine($"Round-trip email: {roundTrip.CustomerEmail}");
        return 0;
    }

    static void RunProbe()
    {
        var customerType = typeof(Customer);
        var assembly = customerType.Assembly;

        Console.WriteLine($"typeof(Customer).FullName = {customerType.FullName}");
        Console.WriteLine($"base type: {customerType.BaseType?.FullName}");

        var typesNamedCustomer = assembly.GetTypes().Count(t => t.Name == "Customer");
        Console.WriteLine($"types named 'Customer' in assembly: {typesNamedCustomer}");

        var properties = customerType.GetProperties(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly)
            .Select(p => p.Name).OrderBy(n => n).ToList();
        Console.WriteLine($"declared properties: {string.Join(", ", properties)}");

        var methods = customerType.GetMethods(
                BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static | BindingFlags.Instance | BindingFlags.DeclaredOnly)
            .Where(m => !m.IsSpecialName)
            .Select(m => m.Name).OrderBy(n => n).ToList();
        Console.WriteLine($"declared methods: {string.Join(", ", methods)}");

        var idDeclaringType = customerType.GetProperty("Id")?.DeclaringType;
        var validateDeclaringType = customerType.GetMethod("IsValidEmail")?.DeclaringType;
        Console.WriteLine($"Id.DeclaringType: {idDeclaringType?.FullName}");
        Console.WriteLine($"IsValidEmail.DeclaringType: {validateDeclaringType?.FullName}");
        Console.WriteLine($"same declaring type: {idDeclaringType == validateDeclaringType}");

        var regexMethod = customerType.GetMethod("EmailFormat", BindingFlags.NonPublic | BindingFlags.Static);
        Console.WriteLine($"EmailFormat partial method implemented: {regexMethod != null}");
    }
}
