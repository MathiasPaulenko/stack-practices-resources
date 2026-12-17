using System.Text.RegularExpressions;

// Customer.custom.cs — hand-written business logic.
// The scaffold never touches this file: edit it freely.
public partial class Customer
{
    [GeneratedRegex(@"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
    private static partial Regex EmailFormat();

    public bool IsValidEmail()
    {
        return EmailFormat().IsMatch(Email);
    }

    public string GetDisplayName()
    {
        return $"{Name} <{Email}>";
    }
}
