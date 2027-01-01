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

    // Directions differing by 90 degrees describe the same rectangular frame.
    static func dimensions(_ walls: [Wall]) -> [Double]? {
        guard walls.count >= 3, let main = walls.max(by: { $0.length < $1.length }) else { return nil }
        var angles = [Double]()
        var cosine = 0.0, sine = 0.0
        for wall in walls {
            guard (0.1...1000).contains(wall.length), (0.1...1000).contains(wall.height),
                  wall.center.x.isFinite, wall.center.y.isFinite,
                  (0.9...1.1).contains(hypot(wall.direction.x, wall.direction.y)) else { return nil }
            let angle = atan2(Double(wall.direction.y), Double(wall.direction.x))
            angles.append(angle)
            cosine += Double(wall.length) * cos(4 * angle)
            sine += Double(wall.length) * sin(4 * angle)
        }
        let reference = atan2(Double(main.direction.y), Double(main.direction.x))
        let mean = atan2(sine, cosine) / 4
        let quarter = Double.pi / 2
        let orientation = mean + ((reference - mean) / quarter).rounded() * quarter
        let axis = SIMD2<Double>(cos(orientation), sin(orientation))
        let normal = SIMD2<Double>(-axis.y, axis.x)
        var along = 0
        var ends = [SIMD2<Double>]()
        for (wall, angle) in zip(walls, angles) {
            let alignment = abs(cos(angle - orientation))
            guard alignment >= 0.985 || alignment <= 0.17 else { return nil }
            if alignment >= 0.985 { along += 1 }
            let center = SIMD2<Double>(Double(wall.center.x), Double(wall.center.y))
            let offset = SIMD2<Double>(cos(angle), sin(angle)) * (Double(wall.length) / 2)
            ends.append(center - offset)
            ends.append(center + offset)
        }
        let heights = walls.map { Double($0.height) }.sorted()
        let height = (heights[(walls.count - 1) / 2] + heights[walls.count / 2]) / 2
        guard along > 0, along < walls.count, heights.last! - heights.first! <= 0.25 else { return nil }
        func span(_ direction: SIMD2<Double>) -> Double {
            let positions = ends.map { ($0 * direction).sum() }
            return positions.max()! - positions.min()!
        }
        let sizes = [span(axis), span(normal), height]
        guard sizes.allSatisfy({ (0.1...1000).contains($0) }) else { return nil }
        return sizes.map { ($0 * 1000).rounded() / 1000 }
    }
}
