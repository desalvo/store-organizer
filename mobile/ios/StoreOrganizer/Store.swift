import UIKit
import WebKit
import SwiftUI

let supportedLanguages = ["auto", "it", "en", "fr", "de"]
var mobileLanguage: String { UserDefaults.standard.string(forKey:"mobileLanguage") ?? "auto" }

func tr(_ key: String) -> String {
    if mobileLanguage != "auto", let path = Bundle.main.path(forResource:mobileLanguage,ofType:"lproj"),
       let bundle = Bundle(path:path) { return bundle.localizedString(forKey:key,value:nil,table:nil) }
    return NSLocalizedString(key,comment:"")
}

@main final class Store: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication, configurationForConnecting session: UISceneSession,
                     options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let config = UISceneConfiguration(name: nil, sessionRole: session.role)
        config.sceneClass = UIWindowScene.self
        config.delegateClass = Scene.self
        return config
    }
}

final class Scene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else { return }
        let window = UIWindow(windowScene: scene)
        window.rootViewController = Client()
        self.window = window
        window.makeKeyAndVisible()
    }
}

final class Client: UIViewController, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    private var base = Survey.server(UserDefaults.standard.string(forKey: "server") ?? "")
    private var web: WKWebView!
    private var page = 0
    private var downloads = [ObjectIdentifier:URL]()
    private let bar = UIToolbar()
    private var webBottom: NSLayoutConstraint?
    private func immersive(_ enabled: Bool) {
        bar.isHidden = enabled
        webBottom?.isActive = false
        let bottom = enabled ? view.safeAreaLayoutGuide.bottomAnchor : bar.topAnchor
        webBottom = web.bottomAnchor.constraint(equalTo:bottom)
        webBottom?.isActive = true
    }
    private var requested = false
    private var local: LocalStore?

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        bar.tintColor = .label
        bar.translatesAutoresizingMaskIntoConstraints = false
        bar.items = [UIBarButtonItem(title: tr("undo_button"),style:.plain,target:self,action:#selector(back)),
                     UIBarButtonItem.flexibleSpace(),
                     UIBarButtonItem(image: UIImage(systemName:"house"),style:.plain,target:self,action:#selector(home)),
                     UIBarButtonItem.flexibleSpace(),
                     UIBarButtonItem(title:tr("address"),style:.plain,target:self,action:#selector(settings))]
        bar.items?[2].accessibilityLabel = tr("home_button")
        view.addSubview(bar)
        let safe = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([bar.bottomAnchor.constraint(equalTo:safe.bottomAnchor),
            bar.leadingAnchor.constraint(equalTo:safe.leadingAnchor),bar.trailingAnchor.constraint(equalTo:safe.trailingAnchor)])
        makeBrowser()
    }
    private func makeBrowser() {
        let config = WKWebViewConfiguration()
        config.applicationNameForUserAgent = "StoreOrganizerMobile/1"
        config.allowsInlineMediaPlayback = true
        // Older connected servers may lack the manipulation rule. Preserve
        // pinch accessibility and custom gestures inside the map canvas.
        config.userContentController.addUserScript(WKUserScript(
            source: "document.documentElement.style.touchAction = 'manipulation'",
            injectionTime: .atDocumentEnd, forMainFrameOnly: true))
        if #available(iOS 17.0, *) { config.applicationNameForUserAgent = "StoreOrganizerMobile/1 StoreOrganizerMaterials/1" }
        web = WKWebView(frame:.zero,configuration:config)
        web.uiDelegate = self
        web.navigationDelegate = self
        web.allowsBackForwardNavigationGestures = true
        web.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(web)
        let safe = view.safeAreaLayoutGuide
        immersive(false)
        NSLayoutConstraint.activate([web.topAnchor.constraint(equalTo:safe.topAnchor),
            web.leadingAnchor.constraint(equalTo:safe.leadingAnchor),
            web.trailingAnchor.constraint(equalTo:safe.trailingAnchor)])
    }
    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        if !requested { requested = true; home() }
    }
    private func trusted(_ url: URL?) -> Bool { base != nil && Survey.origin(url) == base }
    @objc func back() {
        if let local { local.back() }
        else if web.canGoBack { web.goBack() }
    }
    @objc func home() {
        guard let base, let url = URL(string: base+"/") else { settings(); return }
        hideSetup()
        syncLanguage { [weak self] in
            guard let self, self.base == base else { return }
            self.web.load(URLRequest(url:url))
        }
    }
    private func message(_ text: String, confirm: Bool = false, callback: @escaping (Bool)->Void = { _ in }) {
        guard presentedViewController == nil else { callback(false); return }
        let alert = UIAlertController(title:"Store Organizer",message:text,preferredStyle:.alert)
        if confirm { alert.addAction(UIAlertAction(title:tr("cancel"),style:.cancel) { _ in callback(false) }) }
        alert.addAction(UIAlertAction(title:"OK",style:.default) { _ in callback(true) })
        present(alert,animated:true)
    }
    private func hideSetup() {
        local?.view.removeFromSuperview()
        local = nil
        web.isHidden = false
    }
    @objc func settings() {
        if let local { local.view.evaluateJavaScript("welcome()"); return }
        do {
            let setup = try LocalStore(server:base) { [weak self] event,value in
                self?.handleLocal(event,value)
            }
            local = setup
            let pane = setup.view
            web.isHidden = true
            view.addSubview(pane)
            let safe = view.safeAreaLayoutGuide
            NSLayoutConstraint.activate([pane.topAnchor.constraint(equalTo:safe.topAnchor),
                pane.bottomAnchor.constraint(equalTo:bar.topAnchor),
                pane.leadingAnchor.constraint(equalTo:safe.leadingAnchor),
                pane.trailingAnchor.constraint(equalTo:safe.trailingAnchor)])
        } catch { message(tr("offline")) }
    }
    private func handleLocal(_ event: String, _ value: String) {
        guard local != nil else { return }
        switch event {
        case "language":
            guard supportedLanguages.contains(value) else { return }
            UserDefaults.standard.set(value,forKey:"mobileLanguage")
            UserDefaults.standard.set(true,forKey:"applyLanguage")
            bar.items?[0].title = tr("undo_button")
            bar.items?[2].accessibilityLabel = tr("home_button")
        case "about":
            let about = UIHostingController(rootView: AboutStore { [weak self] in
                self?.dismiss(animated:true)
            })
            present(about,animated:true)
        case "close":
            if base != nil {
                if UserDefaults.standard.bool(forKey:"applyLanguage") { home() }
                else { hideSetup() }
            }
        case "connect":
            guard let url = Survey.server(value) else { message(tr("invalid")); return }
            if url == base { home(); return }
            if base != nil {
                message(tr("switch_server"),confirm:true) { ok in if ok { self.change(url) } }
            } else { change(url) }
        default: break
        }
    }

    // Only write a preference after a user selection or switch of server.
    // The authenticated site's own language control stays authoritative afterwards.
    private func syncLanguage(_ completion: @escaping () -> Void) {
        let defaults = UserDefaults.standard
        guard defaults.bool(forKey:"applyLanguage"), let base, let host = URL(string:base)?.host
        else { completion(); return }
        let automatic = mobileLanguage == "auto"
        let props: [HTTPCookiePropertyKey:Any] = [
            .name:"so_language", .value:automatic ? "auto" : mobileLanguage, .path:"/",
            .domain:host, .secure:"TRUE", .expires:automatic ? Date.distantPast : Date().addingTimeInterval(31536000),
            HTTPCookiePropertyKey("HttpOnly"):"TRUE", HTTPCookiePropertyKey("SameSite"):"Lax"]
        guard let cookie = HTTPCookie(properties:props) else { completion(); return }
        web.configuration.websiteDataStore.httpCookieStore.setCookie(cookie) {
            defaults.removeObject(forKey:"applyLanguage")
            completion()
        }
    }
    private func change(_ url: String) {
        hideSetup()
        base = nil
        web.stopLoading()
        web.removeFromSuperview()
        bar.isUserInteractionEnabled = false
        WKWebsiteDataStore.default().removeData(ofTypes:WKWebsiteDataStore.allWebsiteDataTypes(),modifiedSince:.distantPast) {
            self.base = url
            UserDefaults.standard.set(url,forKey:"server")
            UserDefaults.standard.set(mobileLanguage != "auto",forKey:"applyLanguage")
            self.makeBrowser()
            self.bar.isUserInteractionEnabled = true
            self.home()
        }
    }
    private func capture(_ room: Bool, samples: Bool = false) {
        let camera = Capture()
        let current = page
        camera.mapping = room
        camera.collectSamples = samples
        camera.deliver = { [weak self] value in
            guard let self, self.page == current, self.trusted(self.web.url) else { return }
            guard let value else { self.message(tr("camera_error")); return }
            let script = room ? "window.storeRoom?.(value)" : "window.storeScan?.(value)"
            self.web.callAsyncJavaScript(script,arguments:["value":value],in:nil,in:.page,completionHandler:nil)
        }
        let controller = UINavigationController(rootViewController:camera)
        controller.modalPresentationStyle = .fullScreen
        present(controller, animated:true)
    }
    func webView(_ view: WKWebView, didStartProvisionalNavigation navigation: WKNavigation!) { page += 1; immersive(false) }
    func webView(_ view: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if (error as NSError).code != NSURLErrorCancelled { message(tr("offline")) }
    }
    func webView(_ view: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy)->Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        let local = action.sourceFrame.isMainFrame && trusted(action.sourceFrame.request.url) && trusted(view.url)
        if trusted(url) || (local && url.scheme == "blob") {
            if action.shouldPerformDownload { decisionHandler(.download) }
            else if action.targetFrame == nil { decisionHandler(.cancel); view.load(action.request) }
            else { decisionHandler(.allow) }
            return
        }
        decisionHandler(.cancel)
        guard local, action.navigationType == .linkActivated else { return }
        if url.absoluteString == "storeorganizer://scan", view.url?.path == "/reader" { capture(false) }
        else if url.absoluteString == "storeorganizer://materials", view.url?.path == "/work/mapper" {
            let alert = UIAlertController(title:tr("surface_title"), message:tr("surface_notice"), preferredStyle:.alert)
            alert.addAction(UIAlertAction(title:tr("undo_button"),style:.cancel))
            alert.addAction(UIAlertAction(title:tr("surface_title"),style:.default) { [weak self] _ in
                guard let self, self.trusted(self.web.url), self.web.url?.path == "/work/mapper" else { return }
                self.capture(true,samples:true)
            })
            present(alert, animated:true)
        }
        else if url.absoluteString == "storeorganizer://room", view.url?.path == "/work/mapper" { capture(true) }
        else if view.url?.path == "/work/mapper", ["storeorganizer://expand","storeorganizer://collapse"].contains(url.absoluteString) {
            immersive(url.host == "expand")
        }
        else if Survey.origin(url) != nil { UIApplication.shared.open(url) }
    }
    func webView(_ view: WKWebView, decidePolicyFor response: WKNavigationResponse, decisionHandler: @escaping (WKNavigationResponsePolicy)->Void) {
        guard trusted(response.response.url) || (trusted(view.url) && response.response.url?.scheme == "blob")
        else { decisionHandler(.cancel); return }
        let header = (response.response as? HTTPURLResponse)?.value(forHTTPHeaderField:"Content-Disposition")
        decisionHandler(!response.canShowMIMEType || header?.lowercased().hasPrefix("attachment") == true ? .download : .allow)
    }
    func webView(_ view: WKWebView, runJavaScriptAlertPanelWithMessage text: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ()->Void) {
        message(text) { _ in completionHandler() }
    }
    func webView(_ view: WKWebView, runJavaScriptConfirmPanelWithMessage text: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool)->Void) {
        message(text,confirm:true,callback:completionHandler)
    }
    func webView(_ view: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin, initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision)->Void) {
        decisionHandler(frame.isMainFrame && trusted(frame.request.url) && trusted(view.url) ? .prompt : .deny)
    }
    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) { download.delegate = self }
    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) { download.delegate = self }
    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String, completionHandler: @escaping (URL?)->Void) {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let file = folder.appendingPathComponent((suggestedFilename as NSString).lastPathComponent)
        guard file.standardizedFileURL.deletingLastPathComponent().path == folder.path,
            (try? FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)) != nil else { completionHandler(nil); return }
        downloads[ObjectIdentifier(download)] = file
        completionHandler(file)
    }
    func downloadDidFinish(_ download: WKDownload) {
        guard let file = downloads.removeValue(forKey:ObjectIdentifier(download)) else { return }
        let sheet = UIActivityViewController(activityItems:[file],applicationActivities:nil)
        sheet.popoverPresentationController?.sourceView = bar
        sheet.completionWithItemsHandler = { _,_,_,_ in try? FileManager.default.removeItem(at:file.deletingLastPathComponent()) }
        present(sheet,animated:true)
    }
    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        if let file = downloads.removeValue(forKey:ObjectIdentifier(download)) {
            try? FileManager.default.removeItem(at:file.deletingLastPathComponent())
        }
        message(tr("save_error"))
    }
}
