def removeDuplicates(self, nums: list[int]) -> int:
        if not nums:
            return []
        # sorting array 
        arr = [nums[0]]
        print("arr",arr)

        firstPoint = nums[0]
        for value in range(1,len(nums)) : 
              print("value",value)
              print("sortNums", nums[value])
              if nums[value] != firstPoint:
                    arr.append(nums[value])
              else:
                    arr.append("_")
                    firstPoint = nums[value]

        return arr, firstPoint

print("removeDuplicates",removeDuplicates(__name__,[1,2,3,1]))
