import UIKit
import AVFoundation
import RoomPlan

final class Capture: UIViewController, RoomCaptureViewDelegate, AVCaptureMetadataOutputObjectsDelegate {
    private let camera = AVCaptureSession()
    private let queue = DispatchQueue(label: "store.scanner")
    private var preview: AVCaptureVideoPreviewLayer?
    private var room: RoomCaptureView?
    private var finished = false
    var mapping = false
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
    }
    @objc func endRoom() {
        navigationItem.rightBarButtonItem?.isEnabled = false
        room?.captureSession.stop()
    }
    func captureView(shouldPresent roomDataForProcessing: CapturedRoomData, error: Error?) -> Bool {
        if error != nil { finish(nil); return false }
        return !finished
    }
    func captureView(didPresent processedResult: CapturedRoom, error: Error?) {
        guard error == nil else { finish(nil); return }
        let walls = processedResult.walls.map { wall -> Wall in
            let matrix = wall.transform.columns
            return Wall(center: [matrix.3.x,matrix.3.z], direction: [matrix.0.x,matrix.0.z],
                        length: wall.dimensions.x, height: wall.dimensions.y)
        }
        finish(Survey.dimensions(walls))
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
        finished = true
        if navigationItem.rightBarButtonItem?.isEnabled == true { room?.captureSession.stop() }
        queue.async { [camera] in if camera.isRunning { camera.stopRunning() } }
        dismiss(animated: true) { [deliver] in deliver?(result) }
    }
}
