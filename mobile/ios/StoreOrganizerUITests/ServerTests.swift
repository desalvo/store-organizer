import XCTest

final class ServerTests: XCTestCase {
    @MainActor
    func testAddressEntryRequiresHTTPS() throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-AppleLanguages", "(en)", "-AppleLocale", "en_US"]
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 60))
        let pane = app.webViews.firstMatch
        let field = pane.textFields.firstMatch
        XCTAssertTrue(field.waitForExistence(timeout: 35))
        let connect = pane.buttons["Connect"]
        XCTAssertTrue(connect.waitForExistence(timeout: 15))
        XCTAssertFalse(connect.isEnabled)
        XCTAssertTrue(pane.buttons["Try demo"].waitForExistence(timeout: 15))
        XCTAssertFalse(connect.isEnabled)
        pane.buttons["Try demo"].tap()
        XCTAssertTrue(pane.buttons["Done"].waitForExistence(timeout: 15))
        XCTAssertTrue(pane.descendants(matching:.any).matching(NSPredicate(format:"label CONTAINS %@", "USB-C")).firstMatch.waitForExistence(timeout: 10))
        pane.buttons["Done"].tap()
        XCTAssertTrue(pane.buttons["Manuals and info"].waitForExistence(timeout: 15))
        pane.buttons["Manuals and info"].tap()
        let version = app.staticTexts["app-version"]
        XCTAssertTrue(version.waitForExistence(timeout: 15))
        XCTAssertTrue(version.label.contains("0.1.24"))
        XCTAssertTrue(version.label.contains("Build 24"))
        XCTAssertTrue(app.staticTexts["Creator · Alessandro De Salvo"].exists)
        for name in ["app", "user", "admin", "agid"] {
            XCTAssertTrue(app.descendants(matching: .any)["manual-" + name].waitForExistence(timeout: 5))
        }
        app.buttons["about-close"].tap()
        XCTAssertTrue(app.buttons["Server Setup"].waitForExistence(timeout: 10))
        field.tap()
        field.typeText("http://store.invalid")
        XCTAssertFalse(connect.isEnabled)
        field.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: "http://store.invalid".count))
        field.typeText("https://store.invalid")
        let enabled = XCTNSPredicateExpectation(predicate: NSPredicate(format:"enabled == true"), object:connect)
        wait(for:[enabled], timeout:10)
        XCTAssertTrue(connect.isEnabled)
    }
}
