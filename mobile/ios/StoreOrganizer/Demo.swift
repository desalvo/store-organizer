import UIKit
import WebKit

// The packaged server pages have their own transient view and no access to the
// inventory browser, file URLs, camera, downloads or native measurement callbacks.
final class LocalStore: NSObject, WKNavigationDelegate {
    let view: WKWebView
    private let server: String
    private let action: (String, String) -> Void

    init(server: String?, action: @escaping (String, String) -> Void) throws {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        view = WKWebView(frame:.zero, configuration:config)
        self.server = server ?? ""
        self.action = action
        super.init()
        guard let file = Bundle.main.url(forResource:"StoreOffline",withExtension:"html")
        else { throw CocoaError(.fileNoSuchFile) }
        let html = try String(contentsOf:file,encoding:.utf8)
        view.navigationDelegate = self
        view.translatesAutoresizingMaskIntoConstraints = false
        view.loadHTMLString(html,baseURL:nil)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        let config = ["language": mobileLanguage, "system": Bundle.main.preferredLocalizations.first ?? "en",
                      "server": server]
        webView.callAsyncJavaScript("window.boot(config)",arguments:["config":config],in:nil,in:.page,completionHandler:nil)
    }

    func webView(_ webView: WKWebView, decidePolicyFor request: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        let url = request.request.url
        if url?.absoluteString == "about:blank" {
            decisionHandler(.allow)
            return
        }
        decisionHandler(.cancel)
        guard request.sourceFrame.isMainFrame, request.targetFrame?.isMainFrame == true,
              let url, url.scheme == "storelocal", let event = url.host else { return }
        let value = URLComponents(url:url,resolvingAgainstBaseURL:false)?.queryItems?.first(where:{$0.name == "v"})?.value
        action(event, value ?? "")
    }
    func back() { view.evaluateJavaScript("window.localBack()") }
}
