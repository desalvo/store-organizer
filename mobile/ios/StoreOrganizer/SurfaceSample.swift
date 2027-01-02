import ARKit
import CoreImage
import simd

/// An opt-in, in-memory colour sample. Never retain camera pixel buffers or
/// persist full photographs. ARKit intrinsics use native landscape pixels.
struct SurfaceSample {
    private static let context = CIContext(options: [.cacheIntermediates: false])
    private let camera: simd_float4x4
    private let intrinsics: simd_float3x3
    private let pixels: [UInt8]
    private let scale: Float
    private let height: Int
    private static let width = 240

    init?(_ frame: ARFrame) {
        guard case .normal = frame.camera.trackingState else { return nil }
        let source = CIImage(cvPixelBuffer: frame.capturedImage)
        let ratio = CGFloat(Self.width) / source.extent.width
        let rows = Int(source.extent.height * ratio)
        guard rows > 0, rows <= 480 else { return nil }
        let small = source.transformed(by: CGAffineTransform(scaleX:ratio,y:ratio))
        var bytes = [UInt8](repeating:0, count:Self.width * rows * 4)
        bytes.withUnsafeMutableBytes { raw in
            Self.context.render(small, toBitmap:raw.baseAddress!, rowBytes:Self.width * 4,
                                bounds:CGRect(x:0,y:0,width:CGFloat(Self.width),height:CGFloat(rows)),
                                format:.RGBA8, colorSpace:CGColorSpaceCreateDeviceRGB())
        }
        pixels = bytes
        height = rows
        scale = Float(ratio)
        camera = frame.camera.transform.inverse
        intrinsics = frame.camera.intrinsics
    }

    /// Reject faces crossing the image edge and choose the largest projected area.
    func patch(_ pose: simd_float4x4, _ size: SIMD3<Float>, minimum: Float) -> (Float, String)? {
        let local = camera * pose
        func project(_ u: Float, _ v: Float, _ z: Float) -> SIMD2<Float>? {
            let p = local * SIMD4<Float>(u * size.x, v * size.y, z, 1)
            guard p.z < -0.12 else { return nil }
            let q = intrinsics * SIMD3<Float>(p.x, -p.y, -p.z)
            let x = q.x * scale / q.z
            let y = q.y * scale / q.z
            guard x >= 0, x < Float(Self.width), y >= 0, y < Float(height) else { return nil }
            return SIMD2<Float>(x,y)
        }
        let depth: Float = local.columns.2.z > 0 ? size.z / 2 : -size.z / 2
        guard let a = project(-0.5,0.5,depth), let b = project(0.5,0.5,depth),
              let c = project(-0.5,-0.5,depth), project(0.5,-0.5,depth) != nil else { return nil }
        let area1: Float = (b.x-a.x)*(c.y-a.y)
        let area2: Float = (b.y-a.y)*(c.x-a.x)
        let score = abs(area1-area2)
        guard score > minimum else { return nil }
        var rgb = Data(capacity:32 * 32 * 3)
        for row in 0..<32 {
            for column in 0..<32 {
                let u = (Float(column) + 0.5) / 32 - 0.5
                let v = 0.5 - (Float(row) + 0.5) / 32
                guard let point = project(u,v,depth) else { return nil }
                let index = 4 * (Int(point.y) * Self.width + Int(point.x))
                rgb.append(contentsOf:pixels[index..<(index+3)])
            }
        }
        return (score,rgb.base64EncodedString())
    }
}
