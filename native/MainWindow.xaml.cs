using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using System.Net.Http;
using System.Text;
using System.Text.Json.Nodes;
using Windows.Storage.Pickers;

namespace VigilAI.Native;
public sealed partial class MainWindow : Window
{
    private readonly Backend api = new();
    private JsonNode? schema, matter;
    private int cid;
    private bool ready, changing;
    private string current = "Overview", section = "Documents";
    private readonly DispatcherTimer timer = new() { Interval = TimeSpan.FromSeconds(3) };
    private bool polling;
    private readonly Dictionary<string,string> composers = new();
    private string composerKey = "";
    private string transcriptVersion = "";
    private TextBlock? courtStatus;
    private int courtStatusCid;
    private bool sendingAi, sessionBusy;
    private string courtVersion="";
    public sealed record Item(int Id, string Title, JsonNode Data);

    public MainWindow()
    {
        InitializeComponent(); Title = Environment.GetEnvironmentVariable("VIGIL_UI_TEST")=="1" ? "VigilAI — SYNTHETIC TEST DATA" : "VigilAI — Native Windows Workspace";
        AppWindow.Resize(new Windows.Graphics.SizeInt32(1450, 940));
        Closed += (_, _) => { timer.Stop(); api.Stop(); };
        timer.Tick += async (_, _) => { if (!polling && ready) { polling = true; try { await LoadTranscript(); await PollCourt(); } catch { } finally { polling = false; } } };
    }
    private async void Loaded(object sender, RoutedEventArgs e)
    {
        await Run(async () =>
        {
            await api.Start(); await Authenticate();
            schema = (await api.Get("desktop/schema"))["components"]!["schemas"];
            Provider.SelectedIndex = 0;
            await LoadMatters(); Nav.SelectedItem = Nav.MenuItems[0]; ready = true; await ShowPage("Overview"); timer.Start();
            Notify("Native desktop ready. Case data remains on this computer.");
        });
    }
    private void Notify(string message, bool error = false) { Status.Message = message; Status.Severity = error ? InfoBarSeverity.Error : InfoBarSeverity.Informational; Status.IsOpen = true; }
    private async Task Run(Func<Task> action) { try { await action(); } catch (Exception e) { Notify(e.Message, true); } }
    private static string S(JsonNode? n, string key) => n?[key]?.ToString() ?? "";
    private static int I(JsonNode? n, string key) => int.TryParse(S(n,key),out var i) ? i : 0;
    private static TextBlock Text(string text, double size = 14) => new() { Text = text, FontSize = size, TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true };
    private Button Button(string title, Func<Task> action)
    {
        var b = new Button { Content = title };
        b.Click += async (_, _) => { b.IsEnabled = false; try { await Run(action); } finally { b.IsEnabled = true; } }; return b;
    }
    private void Heading(string title, string? subtitle = null) { Page.Children.Add(Text(title,28)); if (subtitle != null) Page.Children.Add(Text(subtitle)); }
    private StackPanel Actions(params Button[] buttons) { var row = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8 }; foreach (var b in buttons) row.Children.Add(b); return row; }
    private Border Card(string title, string description, params Button[] buttons)
    {
        var panel = new StackPanel { Spacing = 8 }; panel.Children.Add(Text(title,18)); panel.Children.Add(Text(description));
        if (buttons.Length > 0) panel.Children.Add(Actions(buttons));
        return new Border { Padding = new Thickness(16), CornerRadius = new CornerRadius(8), BorderThickness = new Thickness(1), BorderBrush = (Brush)Application.Current.Resources["CardStrokeColorDefaultBrush"], Child = panel };
    }
    private async Task Authenticate()
    {
        var state = await api.Get("auth/status"); bool setup = state["configured"]?.GetValue<bool>() != true;
        var password = new PasswordBox { Header = setup ? "Choose a password (12–256 characters)" : "Local password", MaxLength = 256 };
        var confirmation = new PasswordBox { Header = "Confirm password", MaxLength = 256 };
        var error = Text(""); var panel = new StackPanel { Spacing = 12 }; panel.Children.Add(Text(setup ? "Protect access to your case workspace. Your password stays on this computer." : "Unlock your local case workspace.")); panel.Children.Add(password);
        if (setup) panel.Children.Add(confirmation); panel.Children.Add(error);
        var dialog = new ContentDialog { XamlRoot = Root.XamlRoot, Title = setup ? "Set up VigilAI" : "Unlock VigilAI", Content = panel, PrimaryButtonText = setup ? "Set password" : "Unlock", DefaultButton = ContentDialogButton.Primary };
        dialog.PrimaryButtonClick += async (_, args) =>
        {
            var deferral = args.GetDeferral();
            try
            {
                if (setup)
                {
                    if (password.Password.Length < 12) throw new Exception("Use at least 12 characters. You can keep editing here.");
                    if (password.Password != confirmation.Password) throw new Exception("The passwords do not match.");
                    await api.Post("desktop/setup", new { password = password.Password });
                }
                await api.Post("auth/login", new { password = password.Password });
            }
            catch (Exception ex) { error.Text = ex.Message; args.Cancel = true; }
            finally { deferral.Complete(); }
        };
        await dialog.ShowAsync(); password.Password = ""; confirmation.Password = "";
    }
    private async void Unlock(object sender, RoutedEventArgs e) => await Run(async () => { await Authenticate(); await ShowPage(current); });
    private async void Lock(object sender, RoutedEventArgs e) => await Run(async () => { await api.Post("auth/logout",new {}); Page.Children.Clear(); Transcript.Children.Clear(); Notify("Workspace locked."); await Authenticate(); await ShowPage(current); });
    private async void Navigate(NavigationView sender, NavigationViewSelectionChangedEventArgs args)
    { if (ready && args.SelectedItem is NavigationViewItem item) await Run(() => ShowPage(item.Tag.ToString()!)); }
    private async Task LoadMatters(int? preferredId = null)
    {
        var overview = await api.Get("overview"); var selected = preferredId ?? (AiMatter.SelectedItem as Item)?.Id;
        changing = true; AiMatter.ItemsSource = overview["cases"]!.AsArray().Select(n => new Item(I(n,"id"),S(n,"title"),n!.DeepClone())).ToList();
        AiMatter.SelectedItem = AiMatter.Items.Cast<Item>().FirstOrDefault(i => i.Id == selected) ?? AiMatter.Items.Cast<Item>().FirstOrDefault(); changing = false; await LoadSessions();
    }
    private async Task ShowPage(string page)
    {
        current = page; Page.Children.Clear();
        if (page == "Overview")
        {
            var overview = await api.Get("overview"); Heading("Your legal workspace", "Prepare carefully. Preserve originals. Check every source.");
            Page.Children.Add(Card("Local library", Describe(overview["corpus"]),Button("Search library",() => ShowPage("Library"))));
            Page.Children.Add(Card("Your matters", $"{overview["cases"]!.AsArray().Count} matters stored locally",Button("Open matters",() => ShowPage("Matters"))));
            Page.Children.Add(Card("Daily updates",Describe(await api.Get("update-status"))));
            Page.Children.Add(Text("Legal records may be metadata-only. Drafts are unsigned preparation material; verify sources and obtain advocate review before reliance."));
        }
        else if (page == "Library") await Library();
        else if (page == "Matters")
        {
            Heading("Matters", "Separate records for each proceeding.");
            Page.Children.Add(Button("Create matter",async () => { if(await Form("Create matter","CaseIn","cases")) { await LoadMatters(cid); await ShowPage("Matters"); } }));
            foreach (var row in (await api.Get("overview"))["cases"]!.AsArray())
            { var n = row!; Page.Children.Add(Card(S(n,"title"),$"{S(n,"number")} · {S(n,"court")} · {S(n,"state")}", Button("Open workspace",async () => { cid=I(n,"id"); await Workspace(); }))); }
        }
        else if (page == "Precedents")
        {
            Heading("Precedents", "Read the holding, source pages, factual fit and contrary authority.");
            Page.Children.Add(Button("Record verified precedent", async () => { if(await Form("Precedent source","PrecedentIn","precedents")) await ShowPage(page); }));
            foreach (var row in (await api.Get("precedents"))["items"]!.AsArray()) { var n=row!; Page.Children.Add(Card(S(n["details"],"citation"),Describe(n),Button("Read source details",() => ShowDetails("Precedent",n)))); }
        }
        else if (page == "Workspace") await Workspace();
        else if (page == "Settings")
        {
            Heading("Updates and backup", "Data directory: " + api.DataDirectory);
            Page.Children.Add(Card("Daily legal library update",Describe(await api.Get("update-status"))));
            Page.Children.Add(Text("Updates run daily at 03:00 IST while this Windows account is signed in, with catch-up at sign-in. Coverage is incremental and failed downloads remain visible."));
            Page.Children.Add(Button("Create encrypted backup", () => Backup(false)));
            Page.Children.Add(Button("Recover backup to a new folder", () => Backup(true)));
            Page.Children.Add(Card("Browser sign-in connections",Describe(await api.Get("subscriptions"))));
        }
    }
    private async Task Library()
    {
        Heading("Legal library", "Search the local corpus. An empty result does not establish that no law exists.");
        var query = new TextBox { Header = "Search terms, provision or case name", PlaceholderText = "Search local legal text" }; Page.Children.Add(query);
        var rows = new StackPanel { Spacing = 12 }; int offset = 0;
        async Task Search()
        {
            rows.Children.Clear();
            foreach (var row in (await api.Get($"library?q={Uri.EscapeDataString(query.Text)}&offset={offset}")).AsArray())
            { var n=row!; rows.Children.Add(Card(S(n,"title"),$"{S(n,"kind")} · {S(n,"status")}\n{S(n,"excerpt")}",Button("Read",async () => await ShowDetails(S(n,"title"),await api.Get("library/"+Uri.EscapeDataString(S(n,"id"))))))); }
            if(rows.Children.Count==0) rows.Children.Add(Text("No matching local records."));
        }
        Page.Children.Add(Actions(Button("Search",async () => { offset=0; await Search(); }), Button("Previous",async () => { offset=Math.Max(0,offset-50); await Search(); }),Button("Next 50",async () => { offset+=50; await Search(); })));
        Page.Children.Add(rows); await Search();
    }
    private async Task Workspace()
    {
        if((AiMatter.SelectedItem as Item)?.Id!=cid)
        {
            changing=true;AiMatter.SelectedItem=AiMatter.Items.Cast<Item>().FirstOrDefault(i=>i.Id==cid);changing=false;
            await LoadSessions();
        }
        courtStatus=null;
        current="Workspace"; Page.Children.Clear(); matter=await api.Get($"cases/{cid}");
        Heading(S(matter,"title"),$"{S(matter,"number")} · {S(matter,"court")}");
        var tabs = new ComboBox { Header = "Workspace section", ItemsSource = new[] { "Documents","Procedure","People","Chronology","Plans","Precedents","Annexures and filing","Compliance","Conduct review","Drafts","eCourts" }, SelectedItem = section, HorizontalAlignment = HorizontalAlignment.Stretch };
        tabs.SelectionChanged += async (_, _) => { if (tabs.SelectedItem is string s) { section=s; await Run(Workspace); } }; Page.Children.Add(tabs);
        var basePath=$"cases/{cid}/";
        async Task Add(string title,string model,string suffix) { if(await Form(title,model,basePath+suffix)) await Workspace(); }
        if(section=="Documents")
        {
            Page.Children.Add(Actions(Button("Upload original",Upload),Button("Export matter",()=>Save(basePath+"export","matter.zip"))));
            foreach(var row in matter["documents"]!.AsArray()) { var n=row!; Page.Children.Add(Card(S(n,"name"),$"{S(n,"kind")} · {S(n,"pages")} pages / blocks · {S(n,"status")}",Button("Read / OCR",()=>Document(I(n,"id"),1)),Button("Save original",()=>Save($"documents/{I(n,"id")}/original",S(n,"name"))),Button("Organize",async()=>{ if(await Form("Organize document","DetailIn",basePath+$"documents/{I(n,"id")}/details",HttpMethod.Put)) await Workspace(); }))); }
        }
        else if(section=="People" || section=="Chronology" || section=="Drafts")
        {
            var suffix=section=="People"?"people":section=="Chronology"?"entries":"drafts";
            Page.Children.Add(Button(section=="Drafts"?"Prepare unsigned notice":"Add record",()=>Add("Add "+section,section=="People"?"PersonIn":section=="Chronology"?"EntryIn":"DraftIn",suffix)));
            foreach(var n in matter[suffix]!.AsArray()) Page.Children.Add(Card(S(n,section=="People"?"name":"title"),Describe(n)));
        }
        else if(section=="Procedure")
        {
            Page.Children.Add(Text("Begin with the actual complaint and appearance notice. Record missing documents explicitly. The documented procedure may differ by jurisdiction and proceeding."));
            Page.Children.Add(Button("Record procedural intake",()=>Add("Procedure and required documents","IntakeIn","procedure")));
            Page.Children.Add(Text(Describe(await api.Get(basePath+"procedure"))));
        }
        else if(section=="Plans")
        {
            Page.Children.Add(Button("Create / revise plan",()=>Add("Evidence-backed plan","PlanIn","plans")));
            foreach(var row in (await api.Get(basePath+"plans")).AsArray())
            { var n=row!; var pid=I(n,"id"); Page.Children.Add(Card(S(n,"title"),Describe(n),Button("Prepare defence",()=>Add("Review defence","DefenceIn",$"plans/{pid}/defence")),Button("Prepare complaint",()=>Add("Review complaint","ComplaintIn",$"plans/{pid}/complaint")))); }
        }
        else if(section=="Precedents")
        {
            Page.Children.Add(Button("Explain precedent applicability",()=>Add("Apply precedent to this matter","ApplicationIn","precedents")));
            Page.Children.Add(Text(Describe(await api.Get(basePath+"precedents"))));
        }
        else if(section=="Annexures and filing")
        {
            Page.Children.Add(Actions(Button("Link proof / annexure",()=>Add("Map a proposition to original pages","ExhibitIn","exhibits")),Button("Add filing step",()=>Add("Where, when and what next","FilingIn","filing-steps"))));
            Page.Children.Add(Button("Export reviewed filing pack",()=>Save(basePath+"filing-pack","filing-pack.zip")));
            Page.Children.Add(Text(Describe(await api.Get(basePath+"packet-review"))));
        }
        else if(section=="Compliance")
        {
            Page.Children.Add(Button("Record timing obligation",()=>Add("Check order and applicability","ObligationIn","compliance")));
            Page.Children.Add(Text(Describe(await api.Get(basePath+"compliance"))));
        }
        else if(section=="Conduct review")
        {
            Page.Children.Add(Text("Build a sourced professional history, check identity, and record concerns alongside contrary evidence. Public records are incomplete. An adverse decision is not a misconduct finding; disciplinary outcomes are determined by the competent authority."));
            Page.Children.Add(Button("Add professional profile",()=>Add("Identify advocate or judge","ConductProfileIn","conduct/profiles")));
            var review=await api.Get(basePath+"conduct");
            foreach(var row in review["profiles"]!.AsArray())
            {
                var p=row!;var pid=I(p,"id");
                Page.Children.Add(Card(S(p,"name"),Describe(p),
                    Button("Search case leads",async()=>await ShowDetails("Unverified local case leads",await api.Get(basePath+$"conduct/{pid}/leads"))),
                    Button("Add sourced case",()=>Add("Record case and exact evidence","ConductRecordIn",$"conduct/{pid}/records"))));
                Page.Children.Add(Actions(Button("Add balanced review",()=>Add("Rule, factual fit and contrary evidence","ConductReviewIn",$"conduct/{pid}/reviews")),
                    Button("Export review pack",()=>Save(basePath+$"conduct/{pid}/pack",$"conduct-review-{pid}.zip"))));
                foreach(var assessment in p["reviews"]!.AsArray())
                {
                    var rid=I(assessment,"id");
                    Page.Children.Add(Button($"Change status of review {rid}",async()=>{if(await Form("Reclassify or withdraw concern","ConductStatusIn",basePath+$"conduct/{pid}/reviews/{rid}/status",HttpMethod.Put))await Workspace();}));
                }
            }
        }
        else if(section=="eCourts")
        {
            Page.Children.Add(Text("Retrieve by CNR opens official eCourts and fills the number. Complete the CAPTCHA and click Search. VigilAI then saves the matching history and accessible direct order PDFs automatically. Your existing matter details stay unchanged; review the captured record before relying on it."));
            Page.Children.Add(Button("Retrieve by CNR",async()=>{if(await Form("Retrieve official court record","RetrieveIn",basePath+"ecourts/retrieve"))await Workspace();}));
            courtStatusCid=cid;
            courtStatus=Text(Describe(await api.Get(basePath+"ecourts/retrieval")));
            Page.Children.Add(courtStatus);
            Page.Children.Add(Button("Link CNR",async()=>{if(await Form("Link official case number","LinkIn",basePath+"ecourts",HttpMethod.Put))await Workspace();}));
            Page.Children.Add(Button("Import public court PDF",()=>Add("Official eCourts PDF","DownloadIn","ecourts/download")));
            Page.Children.Add(Button("Record browser download provenance",()=>Add("Record original source","OriginIn","ecourts/browser-import")));
            Page.Children.Add(Text(Describe(await api.Get(basePath+"ecourts"))));
        }
    }
    private Dictionary<string,List<FormEditor.Choice>> Choices()
    {
        var options=new Dictionary<string,List<FormEditor.Choice>>();
        foreach(var (field, collection) in new[]{("document_id","documents"),("person_id","people"),("lawyer_id","people"),("draft_id","drafts"),("reference_document_id","documents")})
            options[field]=matter?[collection]?.AsArray().Where(n=>field!="lawyer_id" || S(n,"role")=="Own counsel").Select(n=>new FormEditor.Choice($"{S(n,"name")}{S(n,"title")} (#{I(n,"id")})",S(n,"id"))).ToList()??new();
        return options;
    }
    private async Task<bool> Form(string title,string model,string endpoint,HttpMethod? method=null)
    {
        if(schema?[model] is not { } contract) throw new Exception("This form is unavailable: "+model);
        var options=Choices();
        if(model=="ConductReviewIn")
        {
            var profiles=(await api.Get($"cases/{cid}/conduct"))["profiles"]!.AsArray();
            var selected=profiles.FirstOrDefault(p=>endpoint.Contains($"/conduct/{I(p,"id")}/"));
            options["record_id"]=selected?["records"]?.AsArray().Select(r=>new FormEditor.Choice($"Record {I(r,"id")}: {S(r?["details"],"case_reference")}",S(r,"id"))).ToList()??new();
        }
        if(model=="ApplicationIn") options["precedent_id"]=(await api.Get("precedents"))["items"]!.AsArray().Select(n=>new FormEditor.Choice(S(n?["details"],"citation"),S(n,"id"))).ToList();
        var form=new FormEditor(contract,schema,options); var error=Text(""); var body=new StackPanel { Spacing=10, MinWidth=460 }; body.Children.Add(error); body.Children.Add(form.Panel);
        var dialog=new ContentDialog { XamlRoot=Root.XamlRoot,Title=title,Content=new ScrollViewer { Content=body,MaxHeight=570 },PrimaryButtonText="Save for review",CloseButtonText="Cancel" }; bool saved=false;
        dialog.PrimaryButtonClick+=async (_,args)=>{ var defer=args.GetDeferral(); try { var result=await api.Send(method??HttpMethod.Post,endpoint,System.Net.Http.Json.JsonContent.Create(form.Read())); if(model=="CaseIn")cid=I(result,"id"); saved=true; } catch(Exception ex){error.Text=ex.Message;args.Cancel=true;}finally{defer.Complete();} };
        await dialog.ShowAsync(); return saved;
    }
    private async Task Upload()
    {
        var picker=new FileOpenPicker(); WinRT.Interop.InitializeWithWindow.Initialize(picker,WinRT.Interop.WindowNative.GetWindowHandle(this));
        foreach(var ext in new[]{".pdf",".docx",".png",".jpg",".jpeg",".txt",".md"})picker.FileTypeFilter.Add(ext);
        var files=await picker.PickMultipleFilesAsync();
        foreach(var file in files)
        {
            await using var stream=await file.OpenStreamForReadAsync(); using var content=new MultipartFormDataContent(); content.Add(new StreamContent(stream),"file",file.Name); content.Add(new StringContent("Evidence"),"kind");
            await api.Send(HttpMethod.Post,$"cases/{cid}/documents",content);
        }
        await Workspace();
    }
    private async Task Save(string endpoint,string name)
    {
        var picker=new FileSavePicker { SuggestedFileName=Path.GetFileNameWithoutExtension(name) }; var ext=Path.GetExtension(name); if(string.IsNullOrEmpty(ext))ext=".txt";
        picker.FileTypeChoices.Add("Document",new[]{ext}); WinRT.Interop.InitializeWithWindow.Initialize(picker,WinRT.Interop.WindowNative.GetWindowHandle(this));
        var file=await picker.PickSaveFileAsync(); if(file!=null){ await api.Save(endpoint,file.Path); Notify("Saved: "+file.Name); }
    }
    private async Task Document(int id,int page)
    {
        var n=await api.Get($"documents/{id}?page={page}"); Page.Children.Clear(); Heading(S(n,"name"),$"Page / block {page} of {S(n,"pages")} · {S(n,"status")}");
        Page.Children.Add(Actions(Button("Back to matter",Workspace),Button("Previous",()=>Document(id,Math.Max(1,page-1))),Button("Next",()=>Document(id,Math.Min(I(n,"pages"),page+1)))));
        Page.Children.Add(Text(S(n,"text")));
        Page.Children.Add(Button("View original page",async()=>
        {
            using var response=await api.Client.GetAsync($"api/documents/{id}/pages/{page}/image"); response.EnsureSuccessStatusCode();
            using var bytes=new MemoryStream(await response.Content.ReadAsByteArrayAsync());
            var bitmap=new Microsoft.UI.Xaml.Media.Imaging.BitmapImage(); await bitmap.SetSourceAsync(bytes.AsRandomAccessStream());
            await new ContentDialog { XamlRoot=Root.XamlRoot,Title="Original page",Content=new ScrollViewer { Content=new Image { Source=bitmap,Stretch=Stretch.Uniform },MaxHeight=650 },CloseButtonText="Close" }.ShowAsync();
        }));
        var languages=new ComboBox { Header="OCR language",ItemsSource=(await api.Get("ocr/languages"))["languages"]!.AsArray().Select(x=>x!.ToString()).ToList(),SelectedItem="eng" }; Page.Children.Add(languages);
        Page.Children.Add(Button("Propose OCR transcript",async()=>
        {
            var r=await api.Post($"documents/{id}/pages/{page}/ocr",new{languages=new[]{languages.SelectedItem?.ToString()??"eng"}});
            var text=new TextBox { Text=S(r,"candidate"),AcceptsReturn=true,TextWrapping=TextWrapping.Wrap,MaxHeight=400 }; var check=new CheckBox { Content="I compared every line with the original page" }; var panel=new StackPanel { Spacing=10 }; panel.Children.Add(text);panel.Children.Add(check);var error=Text("");panel.Children.Add(error);
            var dialog=new ContentDialog { XamlRoot=Root.XamlRoot,Title="Review OCR — never assume accuracy",Content=panel,PrimaryButtonText="Accept reviewed transcript",CloseButtonText="Leave pending" };
            dialog.PrimaryButtonClick+=async(_,args)=>{var defer=args.GetDeferral();try{await api.Post($"documents/{id}/ocr-reviews/{I(r,"id")}",new{decision="accepted",text=text.Text,compared_with_original=check.IsChecked==true});}catch(Exception ex){error.Text=ex.Message;args.Cancel=true;}finally{defer.Complete();}};
            await dialog.ShowAsync();await Document(id,page);
        }));
    }
    private async Task ShowDetails(string title,JsonNode n) => await new ContentDialog { XamlRoot=Root.XamlRoot,Title=title,Content=new ScrollViewer { Content=Text(Describe(n)),MaxHeight=600 },CloseButtonText="Close" }.ShowAsync();
    private static string Describe(JsonNode? n)
    {
        if(n is JsonArray array)return string.Join("\n\n",array.Select(Describe));
        if(n is JsonObject obj)return string.Join("\n\n",obj.Where(p=>p.Value!=null).Select(p=>FormEditor.Label(p.Key)+": "+Describe(p.Value)));
        var text=n?.ToString()??"";
        if(text.StartsWith('{')||text.StartsWith('[')){try{return Describe(JsonNode.Parse(text));}catch{}}
        return text;
    }
    private string ProviderId => (Provider.SelectedItem as TabViewItem)?.Tag?.ToString()??"codex_subscription";
    private async void SignInProvider(object sender,RoutedEventArgs e)=>await Run(async()=>
    {
        var result=await api.Post($"subscriptions/{ProviderId}/login",new{});
        if(result["url"] is {} value)
        {
            var uri=new Uri(value.ToString());
            if(uri.Scheme!="https"||!(uri.Host=="chatgpt.com"||uri.Host=="auth.openai.com"))throw new Exception("The provider returned an unexpected sign-in address.");
            await Windows.System.Launcher.LaunchUriAsync(uri);
        }
        Notify(S(result,"message"));
    });
    private async void ConnectionStatus(object sender,RoutedEventArgs e)=>await Run(async()=>await ShowDetails("Provider browser sign-in",await api.Get("subscriptions")));
    private async void AiMatterChanged(object sender,SelectionChangedEventArgs e){if(ready&&!changing)await Run(LoadSessions);}
    private async void ProviderChanged(object sender,SelectionChangedEventArgs e){if(ready&&!changing)await Run(LoadSessions);}
    private async void SessionChanged(object sender,SelectionChangedEventArgs e){if(ready&&!changing){SwitchComposer();transcriptVersion="";await Run(LoadTranscript);}}
    private void SwitchComposer()
    {
        composers[composerKey]=Prompt.Text; composerKey=$"{(AiMatter.SelectedItem as Item)?.Id}/{ProviderId}/{(Sessions.SelectedItem as Item)?.Id}";
        Prompt.Text=composers.GetValueOrDefault(composerKey,"");Consent.IsChecked=false;AllowDrafts.IsChecked=false;
        sessionBusy=false;UpdateSendButton();
    }
    private async Task LoadSessions()
    {
        if(AiMatter.SelectedItem is not Item c)return;var previous=(Sessions.SelectedItem as Item)?.Id;
        var provider=ProviderId;var rows=(await api.Get($"cases/{c.Id}/ai-sessions")).AsArray();
        if((AiMatter.SelectedItem as Item)?.Id!=c.Id||provider!=ProviderId)return;
        changing=true;
        Sessions.ItemsSource=rows.Where(n=>S(n,"provider")==ProviderId).Select(n=>new Item(I(n,"id"),S(n,"title"),n!.DeepClone())).ToList();
        Sessions.SelectedItem=Sessions.Items.Cast<Item>().FirstOrDefault(n=>n.Id==previous)??Sessions.Items.Cast<Item>().FirstOrDefault(); changing=false;SwitchComposer();transcriptVersion="";await LoadTranscript();
    }
    private void PromptChanged(object sender,TextChangedEventArgs e)=>UpdateSendButton();
    private void UpdateSendButton()
    {
        if(SendButton is not null)SendButton.IsEnabled=!sendingAi&&!sessionBusy&&!string.IsNullOrWhiteSpace(Prompt?.Text)&&AiMatter.SelectedItem is Item&&Sessions.SelectedItem is Item;
    }
    private async void SendAi(object sender,RoutedEventArgs e)
    {
        if(sendingAi||sessionBusy||string.IsNullOrWhiteSpace(Prompt.Text))return;
        sendingAi=true;UpdateSendButton();
        try { await Run(async()=>{
        if(AiMatter.SelectedItem is not Item c||Sessions.SelectedItem is not Item s)throw new Exception("Select a matter to open its conversation.");
        var key=composerKey;var question=Prompt.Text.Trim();
        await api.Post($"cases/{c.Id}/workspace-ai",new{provider=ProviderId,model=S(s.Data,"model"),session_id=s.Id,question,consent=Consent.IsChecked==true,allow_drafts=AllowDrafts.IsChecked==true});
        composers[key]="";if(composerKey==key)Prompt.Text="";await LoadTranscript();
        }); } finally {sendingAi=false;UpdateSendButton();}
    }
    private async void OpenCourtDocuments(object sender,RoutedEventArgs e)=>await Run(async()=>
    {
        if(AiMatter.SelectedItem is not Item selected)return;
        cid=selected.Id;section="Documents";await Workspace();
    });
    private async Task PollCourt()
    {
        if(AiMatter.SelectedItem is not Item selected)return;
        var job=await api.Get($"cases/{selected.Id}/ecourts/retrieval");
        if((AiMatter.SelectedItem as Item)?.Id!=selected.Id)return;
        var state=S(job,"status");var details=job["details"];
        var ids=details?["document_ids"]?.AsArray();
        CourtProgress.Visibility=state=="not_started"?Visibility.Collapsed:Visibility.Visible;
        CourtProgress.Text=(state=="partial"?"Partial court import":state.Replace('_',' '))+": "+S(details,"message");
        if(state=="partial")CourtProgress.Text+=" Some order files are still missing. Retry Retrieve by CNR.";
        OpenCourtRecords.Visibility=ids?.Count>0?Visibility.Visible:Visibility.Collapsed;
        if(courtStatus is not null&&courtStatusCid==selected.Id)courtStatus.Text=Describe(job);
        var version=$"{selected.Id}:{S(job,"id")}:{state}:{S(job,"updated_at")}";
        if(version==courtVersion)return;courtVersion=version;
        if((state=="complete"||state=="partial")&&ids?.Count>0)
        {
            Notify($"Court import: {ids.Count} document(s) saved."+(state=="partial"?" Some order PDFs are missing; retry retrieval.":""));
            if(current=="Workspace"&&cid==selected.Id&&section=="Documents")await Workspace();
        }
    }
    private async void RefreshAi(object sender,RoutedEventArgs e)=>await Run(LoadTranscript);
    private async Task LoadTranscript()
    {
        if(AiMatter.SelectedItem is not Item c||Sessions.SelectedItem is not Item s){sessionBusy=false;UpdateSendButton();Transcript.Children.Clear();Transcript.Children.Add(Text("Add or select a matter. Its conversations are created automatically."));return;}
        var key=composerKey;var n=await api.Get($"cases/{c.Id}/ai-sessions/{s.Id}");if(key!=composerKey)return;
        sessionBusy=n["runs"]!.AsArray().Any(r=>S(r,"status") is "running" or "queued");UpdateSendButton();
        var version=n.ToJsonString();if(version==transcriptVersion)return;transcriptVersion=version;Transcript.Children.Clear();
        foreach(var row in n["runs"]!.AsArray())
        {
            var r=row!;Transcript.Children.Add(Text("You\n"+S(r,"question")));Transcript.Children.Add(Text(S(r,"status")+"\n"+S(r,"answer")+S(r,"error")));
            if(S(r,"status") is "running" or "queued")Transcript.Children.Add(Button("Stop response",async()=>{await api.Post($"cases/{c.Id}/workspace-ai/{I(r,"id")}/stop",new{});await LoadTranscript();}));
            Transcript.Children.Add(Button("View source/tool activity",async()=>await ShowDetails("AI activity",await api.Get($"cases/{c.Id}/workspace-ai/{I(r,"id")}"))));
        }
    }
    private async Task Backup(bool restore)
    {
        // Backup and recovery use the same authenticated local backend; passwords never enter command lines.
        string path;
        if(restore){var p=new FileOpenPicker();p.FileTypeFilter.Add(".vigilbak");WinRT.Interop.InitializeWithWindow.Initialize(p,WinRT.Interop.WindowNative.GetWindowHandle(this));var f=await p.PickSingleFileAsync();if(f==null)return;path=f.Path;}
        else{var p=new FileSavePicker { SuggestedFileName="VigilAI-backup" };p.FileTypeChoices.Add("Encrypted backup",new[]{".vigilbak"});WinRT.Interop.InitializeWithWindow.Initialize(p,WinRT.Interop.WindowNative.GetWindowHandle(this));var f=await p.PickSaveFileAsync();if(f==null)return;path=f.Path;}
        var password=new PasswordBox { Header="Backup password (at least 12 characters)" };var confirm=new PasswordBox { Header="Confirm backup password" };var destination=new TextBox { Header="New recovery directory (must not exist)" };var panel=new StackPanel { Spacing=10 };panel.Children.Add(password);if(restore)panel.Children.Add(destination);else panel.Children.Add(confirm);var error=Text("");panel.Children.Add(error);
        var d=new ContentDialog { XamlRoot=Root.XamlRoot,Title=restore?"Recover to a separate folder":"Create encrypted backup",Content=panel,PrimaryButtonText=restore?"Recover":"Back up",CloseButtonText="Cancel" };
        d.PrimaryButtonClick+=async(_,args)=>{var defer=args.GetDeferral();try{if(!restore&&password.Password!=confirm.Password)throw new Exception("The backup passwords do not match.");await api.Post("desktop/backup",new{operation=restore?"restore":"create",path,password=password.Password,destination=destination.Text});Notify(restore?"Verified recovery copy created. Active data unchanged.":"Encrypted backup created.");}catch(Exception ex){error.Text=ex.Message;args.Cancel=true;}finally{defer.Complete();}};
        await d.ShowAsync();password.Password="";
    }
}
