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
        // Do not connect to any network service in this smoke test.
    }
}
