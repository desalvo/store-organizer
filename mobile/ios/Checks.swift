import Foundation

@main struct Checks {
    static func main() {
        precondition(Survey.server("https://STORE:443/") == "https://store")
        precondition(Survey.server("https://store:444") == "https://store:444")
        for bad in ["http://store","file:///tmp","https://user@store","https://store/#x","https://store/a","https://store?x"] {
            precondition(Survey.server(bad) == nil)
        }
        let walls = [
            Wall(center:[2,3], direction:[0,1], length:6, height:3),
            Wall(center:[0,6], direction:[1,0], length:4, height:3),
            Wall(center:[-2,3], direction:[0,1], length:6, height:3)]
        precondition(Survey.dimensions(walls) == [6,4,3])
        precondition(Survey.dimensions([]) == nil)
        precondition(Survey.dimensions([walls[0], walls[2], walls[0]]) == nil)
        let opposite = Wall(center:[0,0], direction:[-1,0], length:4, height:3)
        precondition(Survey.dimensions(walls + [opposite]) == [6,4,3])
        let high = Wall(center:[0,0], direction:[1,0], length:4, height:4)
        precondition(Survey.dimensions(walls + [high]) == nil)
        let invalid = Wall(center:[.nan,0], direction:[0,1], length:2, height:3)
        precondition(Survey.dimensions(walls + [invalid]) == nil)
    }
}
