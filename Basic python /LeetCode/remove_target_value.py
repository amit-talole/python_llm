class Solution:
    def removeElement(self, nums: list[int], val: int) -> int:
        colletion = []
        count = 0
        for num in nums:
            if num != val:
                colletion.append(num)
            else: 
                count = count + 1
        for i in range(count):
            colletion.append("_")
        return (len(colletion) - count), colletion


solution = Solution()
print("result:",solution.removeElement([1,2,3,2,4,5,6,7,2],2))