namespace RightClickConvertApp.Models;

public class ConversionProfile
{
    public string Name { get; set; }
    public string Extension { get; set; }
    public string Arguments { get; set; }

    public ConversionProfile(string name, string extension, string arguments)
    {
        Name = name;
        Extension = extension;
        Arguments = arguments;
    }

    public override string ToString()
    {
        return Name; // For easy display in ComboBox
    }
}
