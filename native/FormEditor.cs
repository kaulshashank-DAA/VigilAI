using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using System.Text.Json.Nodes;

namespace VigilAI.Native;
// Native controls generated from the same validated contracts used by the backend.
// Optional blank values are omitted; backend defaults and validation remain authoritative.
public sealed class FormEditor
{
    public StackPanel Panel { get; } = new() { Spacing = 12 };
    private readonly Dictionary<string, Func<JsonNode?>> readers = new();
    private readonly JsonNode definitions;
    private readonly Dictionary<string, List<Choice>> choices;
    public sealed record Choice(string Title, string Value) { public override string ToString() => Title; }
    public static string Label(string key) => System.Globalization.CultureInfo.InvariantCulture.TextInfo.ToTitleCase(key.Replace('_', ' '));
    public FormEditor(JsonNode schema, JsonNode definitions, Dictionary<string,List<Choice>>? choices = null)
    {
        this.definitions = definitions; this.choices = choices ?? new();
        schema = Resolve(schema);
        var required = schema["required"]?.AsArray().Select(n => n!.ToString()).ToHashSet() ?? new();
        foreach (var item in schema["properties"]!.AsObject())
        {
            var key = item.Key; var spec = Resolve(item.Value!); bool needed = required.Contains(key);
            var label = Label(key) + (needed ? " *" : "");
            var type = spec["type"]?.ToString();
            if (type == "boolean")
            {
                var check = new CheckBox { Content = label, IsChecked = spec["default"]?.GetValue<bool>() ?? false };
                Panel.Children.Add(check); readers[key] = () => JsonValue.Create(check.IsChecked == true);
            }
            else if (type == "array")
            {
                var itemSchema = Resolve(spec["items"]!);
                var section = new StackPanel { Spacing = 8 };
                section.Children.Add(new TextBlock { Text = label, FontWeight = Microsoft.UI.Text.FontWeights.SemiBold });
                if (itemSchema["type"]?.ToString() == "object")
                {
                    var entries = new List<FormEditor>(); var rows = new StackPanel { Spacing = 12 };
                    var add = new Button { Content = "Add " + Label(key) };
                    add.Click += (_, _) =>
                    {
                        var editor = new FormEditor(itemSchema, definitions, this.choices); entries.Add(editor);
                        var box = new StackPanel { Spacing = 6 }; box.Children.Add(editor.Panel);
                        var remove = new Button { Content = "Remove item" };
                        remove.Click += (_, _) => { entries.Remove(editor); rows.Children.Remove(box); };
                        box.Children.Add(remove); rows.Children.Add(box);
                    };
                    section.Children.Add(rows); section.Children.Add(add);
                    readers[key] = () => new JsonArray(entries.Select(e => (JsonNode)e.Read()).ToArray());
                }
                else
                {
                    var singular = key.EndsWith("_ids") ? key[..^1] : key;
                    if (this.choices.TryGetValue(singular, out var options))
                    {
                        var checks = options.Select(o => (o, new CheckBox { Content = o.Title })).ToList();
                        foreach (var (_, check) in checks) section.Children.Add(check);
                        readers[key] = () => new JsonArray(checks.Where(x => x.Item2.IsChecked == true).Select(x => itemSchema["type"]?.ToString() == "integer" ? (JsonNode)JsonValue.Create(int.Parse(x.o.Value))! : JsonValue.Create(x.o.Value)!).ToArray());
                    }
                    else
                    {
                        var text = new TextBox { PlaceholderText = "One value per line", AcceptsReturn = true, TextWrapping = TextWrapping.Wrap };
                        section.Children.Add(text);
                        readers[key] = () => new JsonArray(text.Text.Split('\n',StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).Select(s => itemSchema["type"]?.ToString() == "integer" ? (JsonNode)JsonValue.Create(int.Parse(s))! : JsonValue.Create(s)!).ToArray());
                    }
                }
                Panel.Children.Add(section);
            }
            else if (spec["enum"] is JsonArray values)
            {
                var combo = new ComboBox { Header = label, HorizontalAlignment = HorizontalAlignment.Stretch, ItemsSource = values.Select(v => v!.ToString()).ToList() };
                if (spec["default"] is { } def) combo.SelectedItem = def.ToString();
                Panel.Children.Add(combo); readers[key] = () => combo.SelectedItem is string s ? JsonValue.Create(s) : needed ? throw new Exception(label + " is required") : null;
            }
            else if (this.choices.TryGetValue(key, out var options))
            {
                var combo = new ComboBox { Header = label, HorizontalAlignment = HorizontalAlignment.Stretch, ItemsSource = options, DisplayMemberPath = "Title" };
                Panel.Children.Add(combo);
                readers[key] = () => combo.SelectedItem is Choice c ? type == "integer" ? JsonValue.Create(int.Parse(c.Value)) : JsonValue.Create(c.Value) : needed ? throw new Exception(label + " is required") : null;
            }
            else
            {
                bool multiline = (spec["maxLength"]?.GetValue<int>() ?? 0) >= 1000;
                var box = new TextBox { Header = label, Text = spec["default"]?.ToString() ?? "", AcceptsReturn = multiline, TextWrapping = TextWrapping.Wrap, MinHeight = multiline ? 80 : 0, MaxHeight = 200 };
                if (spec["maxLength"] is { } max) box.MaxLength = max.GetValue<int>();
                if (spec["format"] is { } format) box.PlaceholderText = format.ToString() == "date" ? "YYYY-MM-DD" : format.ToString();
                if (type == "integer") box.PlaceholderText = "Whole number";
                Panel.Children.Add(box);
                readers[key] = () => string.IsNullOrWhiteSpace(box.Text) ? needed ? throw new Exception(label + " is required") : null
                    : type == "integer" ? JsonValue.Create(int.Parse(box.Text)) : JsonValue.Create(box.Text);
            }
        }
    }
    private JsonNode Resolve(JsonNode node)
    {
        if (node["$ref"] is { } reference) return Resolve(definitions[reference.ToString().Split('/').Last()]!);
        if (node["anyOf"] is JsonArray options) return Resolve(options.First(n => n?["type"]?.ToString() != "null")!);
        return node;
    }
    public JsonObject Read()
    {
        var result = new JsonObject();
        foreach (var (name, read) in readers) { var value = read(); if (value is not null) result[name] = value; }
        return result;
    }
}
