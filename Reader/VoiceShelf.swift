import SwiftUI
import AVFoundation
import UniformTypeIdentifiers

@main struct VoiceShelfApp: App {
    @StateObject private var shelf = Shelf()
    var body: some Scene {
        WindowGroup { ReaderView().environmentObject(shelf) }
    }
}

struct Position: Codable {
    let seconds: Double
    let saved: Date
}

@MainActor final class Shelf: ObservableObject {
    @Published var books = [URL]()
    @Published var current: URL?
    @Published var position = 0.0
    @Published var length = 0.0
    @Published var rate: Float = 1 { didSet { player?.rate = rate } }
    @Published var playing = false
    @Published var message = "选择 iCloud 云盘中的「声线工作台 · 私人书架」文件夹。"
    private let manager = FileManager.default
    private var player: AVAudioPlayer?
    private var root: URL?
    private var access = false
    private var lastWrite = Date.distantPast
    private var newest = Date.distantPast
    private var positions = [URL:Position]()
    private var device: String {
        if let id = UserDefaults.standard.string(forKey:"device") { return id }
        let id = UUID().uuidString
        UserDefaults.standard.set(id,forKey:"device")
        return id
    }

    func restore() {
        guard root == nil, let data = UserDefaults.standard.data(forKey:"shelfURL") else {return}
        var stale = false
        if let url = try? URL(resolvingBookmarkData:data,options:[],relativeTo:nil,bookmarkDataIsStale:&stale) {
            open(url)
        }
    }

    func open(_ folder:URL) {
        guard folder.lastPathComponent=="声线工作台 · 私人书架" else {
            message="请选择「声线工作台 · 私人书架」文件夹。";return
        }
        pause()
        if access {root?.stopAccessingSecurityScopedResource()}
        access=folder.startAccessingSecurityScopedResource()
        root=folder
        current=nil; player=nil; books=[]; positions=[:]
        if let data=try? folder.bookmarkData(options:.minimalBookmark,includingResourceValuesForKeys:nil,relativeTo:nil) {
            UserDefaults.standard.set(data,forKey:"shelfURL")
        }
        refresh()
    }

    func fileID(_ url:URL) -> String { String(url.deletingPathExtension().lastPathComponent.suffix(10)) }

    func refresh() {
        guard let root else {return}
        do {
            let contents = try manager.contentsOfDirectory(at:root,includingPropertiesForKeys:nil,options:.skipsHiddenFiles)
            books = contents.filter { $0.lastPathComponent.range(of:" · [0-9a-f]{10}\\.(mp3|wav)$",options:.regularExpression) != nil }.sorted{$0.lastPathComponent<$1.lastPathComponent}
            positions=[:]
            let markers = (try? manager.contentsOfDirectory(at:root.appendingPathComponent("收听进度"),includingPropertiesForKeys:nil)) ?? []
            for marker in markers where marker.pathExtension=="json" && marker.lastPathComponent.hasPrefix("进度-") {
                guard let book=books.first(where:{marker.lastPathComponent.hasPrefix("进度-"+fileID($0)+"-")}) else {continue}
                if !downloaded(marker) {continue}
                if let data=try? Data(contentsOf:marker),let entry=try? JSONDecoder().decode(Position.self,from:data),
                   entry.saved > (positions[book]?.saved ?? .distantPast) {positions[book]=entry}
            }
            if let url=current,!books.contains(url) { player?.stop();player=nil;current=nil;playing=false }
            if !playing,let url=current,let entry=positions[url],entry.saved>newest {
                seek(entry.seconds,write:false);newest=entry.saved
            }
            message=books.isEmpty ? "书架为空，请在 Mac 发布后等待同步。" : "共 \(books.count) 本 · 暂停时保存进度，换设备前请等待 iCloud 同步。"
        } catch { message="无法读取书架，请重新选择文件夹。" }
    }

    func downloaded(_ url:URL) -> Bool {
        if (try? url.resourceValues(forKeys:[.ubiquitousItemDownloadingStatusKey]))?.ubiquitousItemDownloadingStatus == .notDownloaded {
            try? manager.startDownloadingUbiquitousItem(at:url)
            return false
        }
        return true
    }

    func select(_ url:URL) {
        pause();refresh()
        guard books.contains(url),downloaded(url) else {
            message="正在请求下载，请等 iCloud 完成后再点一下。";return
        }
        do {
            #if os(iOS)
            try AVAudioSession.sharedInstance().setCategory(.playback,mode:.spokenAudio)
            try AVAudioSession.sharedInstance().setActive(true)
            #endif
            let audio=try AVAudioPlayer(contentsOf:url)
            audio.enableRate=true;audio.rate=rate
            current=url;player=audio;length=audio.duration
            newest=positions[url]?.saved ?? .distantPast
            seek(positions[url]?.seconds ?? 0,write:false)
            play()
        } catch { message="无法播放，请确认音频已经下载。" }
    }
    func play(){
        guard let player else{return}
        refresh()
        guard current != nil else{return}
        playing=player.play()
        if !playing {message="启动播放失败，请重新选择本书。"}
    }
    func pause(){
        guard playing else{return}
        player?.pause();playing=false
        position=player?.currentTime ?? position
        save()
    }
    func seek(_ target:Double,write:Bool=true){
        position=min(max(0,target),length)
        player?.currentTime=position
        if write {save()}
    }
    func save(){
        guard let root,let url=current,books.contains(url) else{return}
        let folder=root.appendingPathComponent("收听进度",isDirectory:true)
        let dest=folder.appendingPathComponent("进度-"+fileID(url)+"-"+device+".json")
        let entry=Position(seconds:position,saved:Date())
        do {
            try manager.createDirectory(at:folder,withIntermediateDirectories:true)
            try JSONEncoder().encode(entry).write(to:dest,options:.atomic)
            newest=entry.saved;lastWrite=newest;positions[url]=entry
        } catch {message="播放进度保存失败，请检查文件夹写入权限。"}
    }
    func tick(){
        guard playing,let player else{return}
        if !player.isPlaying {
            playing=false
            if position>length-1 {seek(0)} else {save()}
            return
        }
        position=player.currentTime
        if Date().timeIntervalSince(lastWrite)>15 {save()}
    }
    func time(_ seconds:Double)->String {String(format:"%02d:%02d",Int(seconds)/60,Int(seconds)%60)}
    func progress(_ url:URL)->String { time(positions[url]?.seconds ?? 0) }
}

struct ReaderView:View {
    @EnvironmentObject var shelf:Shelf
    @Environment(\.scenePhase) var phase
    @State var picking=false
    var body:some View {
        VStack(alignment:.leading,spacing:14){
            HStack{
                Label("私人书架",systemImage:"books.vertical.fill").font(.title2.bold())
                Spacer()
                Button("选择文件夹"){picking=true}
                Button(action:shelf.refresh){Image(systemName:"arrow.clockwise")}
            }
            Text(shelf.message).font(.caption).foregroundStyle(.secondary)
            List(shelf.books,id:\.self){url in
                Button {shelf.select(url)} label:{
                    HStack{
                        Image(systemName:shelf.current==url ? "waveform":"book.closed").font(.title2)
                        Text(String(url.deletingPathExtension().lastPathComponent.dropLast(13))).lineLimit(2)
                        Spacer()
                        Text(shelf.progress(url)).monospacedDigit().foregroundStyle(.secondary)
                    }.padding(.vertical,6)
                }.buttonStyle(.plain)
            }.listStyle(.plain)
            if let current=shelf.current {
                Text(String(current.deletingPathExtension().lastPathComponent.dropLast(13))).font(.headline)
                Slider(value:Binding(get:{shelf.position},set:{shelf.seek($0,write:false)}),in:0...max(1,shelf.length),onEditingChanged:{if !$0{shelf.save()}})
                HStack{Text(shelf.time(shelf.position));Spacer();Text(shelf.time(shelf.length))}.monospacedDigit().font(.caption)
                HStack(spacing:18){
                    Button{ shelf.seek(shelf.position-15) }label:{Image(systemName:"gobackward.15")}
                    Button{if shelf.playing{shelf.pause()}else{shelf.play()}}label:{Image(systemName:shelf.playing ? "pause.circle.fill":"play.circle.fill").font(.largeTitle)}
                    Button{ shelf.seek(shelf.position+15) }label:{Image(systemName:"goforward.15")}
                    Spacer()
                    Picker("倍速",selection:$shelf.rate){ForEach([Float(0.75),1,1.25,1.5,2],id:\.self){n in Text("\(n,specifier:"%g")×").tag(n)}}.labelsHidden().fixedSize()
                }.font(.title2).buttonStyle(.plain)
            }
        }.padding(20).tint(.indigo)
        .fileImporter(isPresented:$picking,allowedContentTypes:[.folder]){result in if case let .success(url)=result{shelf.open(url)}}
        .onAppear{shelf.restore()}
        .onReceive(Timer.publish(every:0.4,on:.main,in:.common).autoconnect()){_ in shelf.tick()}
        .onChange(of:phase){_,next in if next == .active{shelf.refresh()}else if shelf.playing{shelf.save()}}
    }
}
