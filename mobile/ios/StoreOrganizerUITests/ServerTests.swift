import XCTest

final class ServerTests: XCTestCase {
    @MainActor
    func testAddressEntryRequiresHTTPS() throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-AppleLanguages", "(en)", "-AppleLocale", "en_US"]
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 60))
        let field = app.textFields["server-address"]
        XCTAssertTrue(field.waitForExistence(timeout: 30))
        let connect = app.alerts.buttons["Connect"]
        XCTAssertTrue(connect.waitForExistence(timeout: 15))
        XCTAssertFalse(connect.isEnabled)
        field.tap()
        field.typeText("http://store.invalid")
        XCTAssertFalse(connect.isEnabled)
        field.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: "http://store.invalid".count))
        field.typeText("https://store.invalid")
        let enabled = XCTNSPredicateExpectation(predicate: NSPredicate(format:"enabled == true"), object:connect)
        wait(for:[enabled], timeout:10)
        XCTAssertTrue(connect.isEnabled)
        XCTAssertTrue(app.alerts.buttons["Cancel"].exists)
        // The demo must ignore even a valid pending address, and must leave defaults untouched.
        app.alerts.buttons["Try demo"].tap()
        let total = app.staticTexts["demo-total"]
        XCTAssertTrue(total.waitForExistence(timeout: 15))
        XCTAssertEqual(total.label, "16")
        app.buttons["Workshop"].tap()
        XCTAssertTrue(app.staticTexts["Labels 50 × 30 mm"].waitForExistence(timeout: 10))
        XCTAssertEqual(total.label, "23")
        app.buttons["demo-close"].tap()
        XCTAssertTrue(app.buttons["HTTPS server"].waitForExistence(timeout: 10))
        app.buttons["HTTPS server"].tap()
        XCTAssertTrue(field.waitForExistence(timeout: 10))
        XCTAssertFalse(connect.isEnabled)
        app.alerts.buttons["Manuals and info"].tap()
        let version = app.staticTexts["app-version"]
        XCTAssertTrue(version.waitForExistence(timeout: 15))
        XCTAssertTrue(version.label.contains("0.1.24"))
        XCTAssertTrue(version.label.contains("Build 24"))
        XCTAssertTrue(app.staticTexts["Creator · Alessandro De Salvo"].exists)
        for name in ["app", "user", "admin", "agid"] {
            XCTAssertTrue(app.descendants(matching: .any)["manual-" + name].waitForExistence(timeout: 5))
        }
        app.buttons["about-close"].tap()
        XCTAssertTrue(app.buttons["HTTPS server"].waitForExistence(timeout: 10))
    }
}
