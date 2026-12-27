import Foundation
let path = URL(fileURLWithPath:CommandLine.arguments[1])
do {
    let meta = try path.resourceValues(forKeys: [.isUbiquitousItemKey,.ubiquitousItemIsUploadedKey,.ubiquitousItemIsUploadingKey,.ubiquitousItemUploadingErrorKey,.ubiquitousItemIsSharedKey])
    if meta.ubiquitousItemIsShared == true { print("shared") }
    else if meta.ubiquitousItemUploadingError != nil { print("error") }
    else if meta.ubiquitousItemIsUploaded == true { print("uploaded") }
    else if meta.ubiquitousItemIsUploading == true { print("uploading") }
    else if meta.isUbiquitousItem == true { print("pending") }
    else { print("local") }
} catch { print("unknown") }
