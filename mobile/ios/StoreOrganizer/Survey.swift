import Foundation

struct Wall {
    let center: SIMD2<Float>
    let direction: SIMD2<Float>
    let length: Float
    let height: Float
}

enum Survey {
    static func origin(_ url: URL?) -> String? {
        guard let url, url.scheme?.lowercased() == "https", let host = url.host?.lowercased(),
              !host.isEmpty, url.user == nil, url.password == nil, (1...65535).contains(url.port ?? 443),
              !host.contains("%"), !host.contains("\\") else { return nil }
        return "https://" + host + (url.port == nil || url.port == 443 ? "" : ":\(url.port!)")
    }
    static func server(_ input: String) -> String? {
        guard let url = URL(string: input), url.query == nil, url.fragment == nil,
              ["","/"].contains(url.path), !input.contains("\\") else { return nil }
        return origin(url)
    }

    // Project both ends of all walls onto axes aligned with the longest wall.
    static func dimensions(_ walls: [Wall]) -> [Double]? {
        guard walls.count >= 3, let main = walls.max(by: { $0.length < $1.length }) else { return nil }
        let length = hypot(main.direction.x, main.direction.y)
        guard length > 0.9 else { return nil }
        let axis = main.direction / length
        let ends = walls.flatMap { w -> [SIMD2<Float>] in
            let offset = w.direction * (w.length / 2)
            return [w.center-offset, w.center+offset]
        }
        func span(_ direction: SIMD2<Float>) -> Float {
            let positions = ends.map { ($0 * direction).sum() }
            return positions.max()! - positions.min()!
        }
        let sizes = [span(axis), span(SIMD2(-axis.y,axis.x)), walls.map(\.height).sorted()[walls.count/2]]
        return sizes.allSatisfy { (0.1...1000).contains($0) } ? sizes.map(Double.init) : nil
    }
}
