import UIKit
import AVFoundation
import RoomPlan
import ARKit
import simd

final class Capture: UIViewController, RoomCaptureViewDelegate, AVCaptureMetadataOutputObjectsDelegate {
    private let camera = AVCaptureSession()
    private let queue = DispatchQueue(label: "store.scanner")
    private var preview: AVCaptureVideoPreviewLayer?
    private var room: RoomCaptureView?
    private var finished = false
    var mapping = false
    var collectSamples = false
    private var samples = [SurfaceSample]()
    private var timer: Timer?
    private var sampleIndex = 0
    @objc private func sampleSurface() {
        if #available(iOS 17.0, *), let frame = room?.captureSession.arSession.currentFrame,
           let sample = SurfaceSample(frame) {
            if samples.count < 48 { samples.append(sample) }
            else { samples[sampleIndex % 48] = sample }
            sampleIndex += 1
        }
    }
    var deliver: ((Any?) -> Void)?

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
        navigationItem.leftBarButtonItem = UIBarButtonItem(barButtonSystemItem: .cancel, target: self, action: #selector(cancel))
        AVCaptureDevice.requestAccess(for: .video) { granted in
            DispatchQueue.main.async { [weak self] in
                guard let self, !self.finished else { return }
                if !granted { self.finish(nil) }
                else if self.mapping { self.startRoom() }
                else { self.startScanner() }
            }
        }
    }
    func startRoom() {
        guard RoomCaptureSession.isSupported else { finish(nil); return }
        let capture = RoomCaptureView(frame: view.bounds)
        capture.autoresizingMask = [.flexibleWidth,.flexibleHeight]
        room = capture
        view.addSubview(capture)
        capture.delegate = self
        navigationItem.rightBarButtonItem = UIBarButtonItem(barButtonSystemItem: .done, target: self, action: #selector(endRoom))
        capture.captureSession.run(configuration: RoomCaptureSession.Configuration())
        if collectSamples {
            timer = Timer.scheduledTimer(timeInterval:0.65, target:self, selector:#selector(sampleSurface),
                                         userInfo:nil, repeats:true)
        }
    }
    @objc func endRoom() {
        navigationItem.rightBarButtonItem?.isEnabled = false
        timer?.invalidate()
        room?.captureSession.stop()
    }
    func captureView(shouldPresent roomDataForProcessing: CapturedRoomData, error: Error?) -> Bool {
        if error != nil { finish(nil); return false }
        return !finished
    }
    func captureView(didPresent processedResult: CapturedRoom, error: Error?) {
        guard error == nil else { finish(nil); return }
        // Preserve the full pose in the acquisition frame. The common editor
        // chooses a floor origin and retains the transform with each detection.
        var detections = [[String: Any]]()
        func record(_ id: UUID, _ kind: String, _ category: String, _ confidence: String,
                    _ size: SIMD3<Float>, _ pose: simd_float4x4) {
            var matrix = [Double]()
            for i in 0..<4 {
                for j in 0..<4 { matrix.append(Double(pose[i][j])) }
            }
            var data: [String:Any] = ["id":id.uuidString, "kind":kind, "category":category,
                "confidence":confidence, "transform":matrix, "width":Double(size.x),
                "height":Double(size.y), "depth":Double(size.z)]
            var area: Float = 128
            for sample in samples {
                if let (score,texture) = sample.patch(pose,size,minimum:area) {
                    area = score
                    data["texture"] = texture
                }
            }
            detections.append(data)
        }
        let groups: [(String, [CapturedRoom.Surface])] = [
            ("wall",processedResult.walls), ("door",processedResult.doors),
            ("window",processedResult.windows), ("opening",processedResult.openings)]
        for (kind, surfaces) in groups {
            for s in surfaces {
                record(s.identifier, kind, String(describing:s.category), String(describing:s.confidence),
                       s.dimensions, s.transform)
            }
        }
        for item in processedResult.objects {
            record(item.identifier, "object", String(describing:item.category),
                   String(describing:item.confidence), item.dimensions, item.transform)
        }
        guard !detections.isEmpty else { finish(nil); return }
        finish(["source":"RoomPlan", "detections":detections] as [String:Any])
    }
    func startScanner() {
        title = tr("prompt_scan")
        guard let device = AVCaptureDevice.default(for: .video),
              let input = try? AVCaptureDeviceInput(device: device), camera.canAddInput(input) else { finish(nil); return }
        camera.addInput(input)
        let output = AVCaptureMetadataOutput()
        guard camera.canAddOutput(output) else { finish(nil); return }
        camera.addOutput(output)
        let types: [AVMetadataObject.ObjectType] = [.qr,.ean8,.ean13,.upce,.code39,.code93,.code128,.dataMatrix,.pdf417,.aztec,.itf14]
        output.setMetadataObjectsDelegate(self, queue: .main)
        output.metadataObjectTypes = types.filter { output.availableMetadataObjectTypes.contains($0) }
        let layer = AVCaptureVideoPreviewLayer(session: camera)
        layer.videoGravity = .resizeAspectFill
        view.layer.insertSublayer(layer, at: 0)
        preview = layer
        view.setNeedsLayout()
        queue.async { [camera] in camera.startRunning() }
    }
    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        preview?.frame = view.bounds
        if let n = view.window?.windowScene?.interfaceOrientation.rawValue, let o = AVCaptureVideoOrientation(rawValue: n) {
            preview?.connection?.videoOrientation = o
        }
    }
    func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objects: [AVMetadataObject], from connection: AVCaptureConnection) {
        guard let code = (objects.first as? AVMetadataMachineReadableCodeObject)?.stringValue else { return }
        finish(code.count <= 4096 ? code : nil)
    }
    @objc func cancel() {
        deliver = nil
        finish(nil)
    }
    func finish(_ result: Any?) {
        guard !finished else { return }
        timer?.invalidate()
        samples.removeAll()
        finished = true
        if navigationItem.rightBarButtonItem?.isEnabled == true { room?.captureSession.stop() }
        queue.async { [camera] in if camera.isRunning { camera.stopRunning() } }
        dismiss(animated: true) { [deliver] in deliver?(result) }
    }
}
